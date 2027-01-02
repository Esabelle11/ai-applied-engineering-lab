"""Optional FastAPI browser adapter; does not change the SDK or CLI.

Run locally with: uv run --extra playground python -m apps.playground.backend
"""

from __future__ import annotations

import hmac
import os
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from applied_ai.core.exceptions import ConfigurationError, LLMError

from .civic_live import CivicInput, chat
from .debate_live import DebateInput, generate_debate
from .math_live import MathInput, solve
from .prompt_live import PromptInput, review
from .service import (
    EXAMPLES,
    build_sdk_zip,
    case_media_path,
    civic_chat_examples,
    discover_case_runtime_sources,
    discover_case_study_overviews,
    discover_case_study_sources,
    discover_math_practice,
    discover_patterns,
    discover_sdk_modules,
    execute,
    fetch_free_models,
    math_sample_result,
    prompt_sample_result,
    whybuddy_sample_result,
)
from .whybuddy_live import LessonInput, create

FRONTEND = Path(__file__).resolve().parents[1] / "frontend"


@dataclass(frozen=True)
class PlaygroundConfig:
    """Token and explicit live authorization are server-only settings."""

    token: str | None = None
    enable_live: bool = False
    max_units: int = 80
    concurrency: int = 2

    def __post_init__(self) -> None:
        if self.enable_live and (not self.token or len(self.token) < 16):
            raise ValueError("Live playground requires PLAYGROUND_TOKEN of >=16 characters")
        if not 1 <= self.max_units <= 1000:
            raise ValueError("max_units must be between 1 and 1000")
        if not 1 <= self.concurrency <= 8:
            raise ValueError("concurrency must be between 1 and 8")


class RunInput(BaseModel):
    example_id: str = Field(min_length=1, max_length=100)
    value: str = Field(min_length=1, max_length=3000)
    live: bool = False
    model: str | None = Field(default=None, max_length=200)


class Quota:
    """Atomic process-local budget; restarting server resets it."""

    def __init__(self, max_units: int, concurrency: int) -> None:
        self.max_units = max_units
        self.used = 0
        self._lock = threading.Lock()
        self._semaphore = threading.BoundedSemaphore(concurrency)

    def acquire(self, cost: int) -> None:
        if not self._semaphore.acquire(blocking=False):
            raise HTTPException(429, detail="Playground concurrency limit reached")
        with self._lock:
            if self.used + cost > self.max_units:
                self._semaphore.release()
                raise HTTPException(429, detail="Playground session budget exhausted")
            self.used += cost

    def release(self) -> None:
        self._semaphore.release()

    def status(self) -> dict[str, int]:
        with self._lock:
            return {
                "used": self.used,
                "limit": self.max_units,
                "remaining": self.max_units - self.used,
            }


def create_app(config: PlaygroundConfig | None = None) -> FastAPI:
    if config is None:
        config = PlaygroundConfig(token=os.getenv("PLAYGROUND_TOKEN") or None)
    quota = Quota(config.max_units, config.concurrency)
    app = FastAPI(
        title="Applied AI Lab Playground", docs_url=None, redoc_url=None, openapi_url=None
    )
    app.state.playground_quota = quota
    app.mount("/static", StaticFiles(directory=FRONTEND), name="static")

    @app.middleware("http")
    async def security_headers(request: Request, call_next: Any) -> Any:
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Cache-Control"] = "no-store"
        response.headers["Content-Security-Policy"] = (
            "default-src 'none'; script-src 'self'; style-src 'self'; "
            "connect-src 'self'; img-src 'self' data: blob:; media-src 'self' blob:; font-src 'self'; "
            "base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
        )
        return response

    def require_auth(request: Request) -> None:
        if config.token is None and (
            request.client is None
            or request.client.host not in {"127.0.0.1", "::1", "localhost", "testclient"}
        ):
            raise HTTPException(
                403, detail="Tokenless API access is restricted to loopback clients"
            )
        if config.token is not None:
            authorization = request.headers.get("Authorization", "")
            if not authorization.startswith("Bearer ") or not hmac.compare_digest(
                authorization.removeprefix("Bearer "), config.token
            ):
                raise HTTPException(401, detail="Playground access token required")
        if request.method in {"POST", "PUT", "DELETE", "PATCH"}:
            origin = request.headers.get("origin")
            if origin is not None:
                # Reject cross-site requests; same-origin front-end is supported.
                expected = f"{request.url.scheme}://{request.headers.get('host', '')}"
                if origin != expected:
                    raise HTTPException(403, detail="Cross-origin writes are disabled")
            elif config.token is None:
                # Browser writes require Origin if token auth is not in use.
                # CLI / same-machine Python clients should configure a token.
                raise HTTPException(403, detail="Origin required without API token")

    @app.get("/")
    def index() -> FileResponse:
        return FileResponse(FRONTEND / "index.html")

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/api/mode")
    def mode() -> dict[str, str]:
        return {"mode": "local"}

    @app.get("/api/settings")
    def settings(_auth: None = Depends(require_auth)) -> dict[str, Any]:
        return {
            "mode": "local-playground",
            "live_enabled": config.enable_live,
            "auth_required": config.token is not None,
            "sandbox_enabled": False,
            "quotas": quota.status(),
        }

    @app.get("/api/sdk/download")
    def download_sdk(_auth: None = Depends(require_auth)) -> Response:
        return Response(
            build_sdk_zip(),
            media_type="application/zip",
            headers={"Content-Disposition": 'attachment; filename="applied-ai-sdk.zip"'},
        )

    @app.get("/api/catalog")
    def catalog(_auth: None = Depends(require_auth)) -> dict[str, Any]:
        return {
            "patterns": discover_patterns(),
            "sdk_modules": discover_sdk_modules(),
            "examples": [e.__dict__ for e in EXAMPLES],
        }

    @app.get("/api/case-studies/overviews")
    def case_study_overviews(_auth: None = Depends(require_auth)) -> dict[str, Any]:
        return {"overviews": discover_case_study_overviews()}

    @app.get("/api/case-studies/sources")
    def case_study_sources(_auth: None = Depends(require_auth)) -> dict[str, Any]:
        return {
            "case_studies": discover_case_study_sources(),
            "runtime": discover_case_runtime_sources(),
        }

    @app.get("/api/case-studies/math-problems")
    def case_math_problems(_auth: None = Depends(require_auth)) -> dict[str, Any]:
        return {"problems": discover_math_practice()}

    @app.get("/api/case-studies/media/{media_id}")
    def case_media(media_id: str, _auth: None = Depends(require_auth)) -> FileResponse:
        try:
            return FileResponse(case_media_path(media_id))
        except LookupError:
            raise HTTPException(404, detail="Case-study media not found") from None

    @app.get("/api/free-models")
    def free_models(_auth: None = Depends(require_auth)) -> dict[str, Any]:
        if not config.enable_live:
            raise HTTPException(403, detail="Live providers disabled")
        import httpx

        try:
            return {"models": fetch_free_models()}
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
            raise HTTPException(502, detail="OpenRouter model catalog unavailable") from exc

    @app.get("/api/case-studies/civic-examples")
    def civic_examples(_auth: None = Depends(require_auth)) -> dict[str, Any]:
        return civic_chat_examples()

    @app.post("/api/case-studies/whybuddy-lesson")
    def whybuddy_lesson(
        payload: LessonInput, request: Request, _auth: None = Depends(require_auth)
    ) -> dict[str, Any]:
        if not config.enable_live:
            raise HTTPException(403, detail="Live providers disabled; restart with explicit opt-in")
        key = request.headers.get("x-openrouter-key", "")
        if not key.strip() or len(key) > 512:
            raise HTTPException(400, detail="An OpenRouter API key is required")
        quota.acquire(1)
        try:
            return {"result": create(payload, api_key=key), "quota": quota.status()}
        except ValueError as exc:
            raise HTTPException(400, detail=str(exc)) from exc
        except LLMError as exc:
            raise HTTPException(
                502, detail={"category": exc.category, "message": "Provider operation failed"}
            ) from exc
        finally:
            quota.release()

    @app.get("/api/case-studies/whybuddy-sample")
    def whybuddy_sample(_auth: None = Depends(require_auth)) -> dict[str, Any]:
        return whybuddy_sample_result()

    @app.get("/api/case-studies/prompt-sample")
    def prompt_sample(_auth: None = Depends(require_auth)) -> dict[str, Any]:
        return prompt_sample_result()

    @app.post("/api/case-studies/prompt-review")
    def prompt_review(
        payload: PromptInput, request: Request, _auth: None = Depends(require_auth)
    ) -> dict[str, Any]:
        if not config.enable_live:
            raise HTTPException(403, detail="Live providers disabled; restart with explicit opt-in")
        key = request.headers.get("x-openrouter-key", "")
        if not key.strip() or len(key) > 512:
            raise HTTPException(400, detail="An OpenRouter API key is required")
        quota.acquire(1)
        try:
            return {"result": review(payload, api_key=key), "quota": quota.status()}
        except ValueError as exc:
            raise HTTPException(400, detail=str(exc)) from exc
        except LLMError as exc:
            raise HTTPException(
                502, detail={"category": exc.category, "message": "Provider operation failed"}
            ) from exc
        finally:
            quota.release()

    @app.get("/api/case-studies/math-sample")
    def math_sample(_auth: None = Depends(require_auth)) -> dict[str, Any]:
        return math_sample_result()

    @app.post("/api/case-studies/math-run")
    def math_run(
        payload: MathInput, request: Request, _auth: None = Depends(require_auth)
    ) -> dict[str, Any]:
        if not config.enable_live:
            raise HTTPException(403, detail="Live providers disabled; restart with explicit opt-in")
        key = request.headers.get("x-openrouter-key", "")
        if not key.strip() or len(key) > 512:
            raise HTTPException(400, detail="An OpenRouter API key is required")
        quota.acquire(4)
        try:
            return {"result": solve(payload, api_key=key), "quota": quota.status()}
        except ValueError as exc:
            raise HTTPException(400, detail=str(exc)) from exc
        except LLMError as exc:
            raise HTTPException(
                502, detail={"category": exc.category, "message": "Provider operation failed"}
            ) from exc
        finally:
            quota.release()

    @app.post("/api/case-studies/civic-chat")
    def civic_chat(
        payload: CivicInput, request: Request, _auth: None = Depends(require_auth)
    ) -> dict[str, Any]:
        if not config.enable_live:
            raise HTTPException(403, detail="Live providers disabled; restart with explicit opt-in")
        key = request.headers.get("x-civic-key", "")
        if not key.strip() or len(key) > 512:
            raise HTTPException(400, detail="A provider API key is required")
        quota.acquire(2)
        try:
            return {"result": chat(payload, api_key=key), "quota": quota.status()}
        except ValueError as exc:
            raise HTTPException(400, detail=str(exc)) from exc
        except LLMError as exc:
            raise HTTPException(
                502, detail={"category": exc.category, "message": "Provider operation failed"}
            ) from exc
        finally:
            quota.release()

    @app.post("/api/case-studies/debate")
    def live_debate(
        payload: DebateInput, request: Request, _auth: None = Depends(require_auth)
    ) -> dict[str, Any]:
        if not config.enable_live:
            raise HTTPException(403, detail="Live providers disabled; restart with explicit opt-in")
        model_key = request.headers.get("x-openrouter-key", "")
        tts_key = request.headers.get("x-tts-key", "")
        if any(not key.strip() or len(key) > 512 for key in (model_key, tts_key)):
            raise HTTPException(400, detail="Both OpenRouter and TTS.ai API keys are required")
        quota.acquire(14)
        try:
            return {
                "result": generate_debate(payload, openrouter_key=model_key, tts_key=tts_key),
                "quota": quota.status(),
            }
        except ValueError as exc:
            raise HTTPException(400, detail=str(exc)) from exc
        except ConfigurationError as exc:
            raise HTTPException(503, detail=str(exc)) from exc
        except LLMError as exc:
            raise HTTPException(
                502, detail={"category": exc.category, "message": "Provider operation failed"}
            ) from exc
        finally:
            quota.release()

    @app.post("/api/run")
    def run(
        payload: RunInput, request: Request, _auth: None = Depends(require_auth)
    ) -> dict[str, Any]:
        if payload.live and not config.enable_live:
            raise HTTPException(403, detail="Live providers disabled; restart with explicit opt-in")
        quota.acquire(1)
        try:
            return {
                "result": execute(
                    payload.example_id,
                    payload.value,
                    live=payload.live,
                    api_key=request.headers.get("x-openrouter-key"),
                    model=payload.model,
                ),
                "quota": quota.status(),
            }
        except (ValueError, LookupError) as exc:
            raise HTTPException(400, detail=str(exc)) from exc
        except LLMError as exc:
            raise HTTPException(
                502, detail={"category": exc.category, "message": "Provider operation failed"}
            ) from exc
        finally:
            quota.release()

    return app


app = create_app()
