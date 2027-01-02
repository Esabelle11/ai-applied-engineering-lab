"""Public playground boundary. Run only behind a configured HTTPS ingress.

No database is used. Session credentials are signed; quotas and cancellation
are best-effort and local to each instance. Provider keys stay in memory.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import multiprocessing
import re
import signal
import sys
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from applied_ai.core.exceptions import ConfigurationError, LLMError
from apps.playground.backend.app import FRONTEND
from apps.playground.backend.civic_live import CivicInput, chat
from apps.playground.backend.debate_live import DebateInput, generate_debate
from apps.playground.backend.math_live import MathInput, solve
from apps.playground.backend.prompt_live import PromptInput, review
from apps.playground.backend.public_store import (
    JobCancelled,
    LimitReached,
    PublicLimits,
    PublicStore,
    SessionInvalid,
)
from apps.playground.backend.service import (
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
from apps.playground.backend.whybuddy_live import LessonInput, create


@dataclass(frozen=True)
class PublicConfig:
    session_secret: bytes = field(repr=False)
    origin: str
    limits: PublicLimits = field(default_factory=PublicLimits)
    additional_origins: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        for origin in (self.origin, *self.additional_origins):
            parsed = urlsplit(origin)
            if (
                parsed.scheme != "https"
                or not parsed.hostname
                or parsed.username
                or parsed.password
                or parsed.path
                or parsed.query
                or parsed.fragment
                or origin.endswith("/")
            ):
                raise ValueError("Public origin must be an exact HTTPS origin without a path")
        if len(self.session_secret) < 32:
            raise ValueError("A random session secret of at least 32 bytes is required")


class PublicRun(BaseModel):
    example_id: str = Field(min_length=1, max_length=100)
    value: str = Field(min_length=1, max_length=3000)
    live: bool = False
    model: str | None = Field(default=None, max_length=200)


def _send_worker_result(pipe: Any, status: int, result: dict[str, Any]) -> None:
    # A disconnected parent must not trigger an exception chain containing
    # provider details in the child process's stderr.
    with contextlib.suppress(BrokenPipeError, EOFError, OSError):
        pipe.send((status, result))


def _worker(
    pipe: Any, operation: str, payload: dict[str, Any], key: str | None, deadline: int
) -> None:
    """Never return exception text or write credentials to persistent state."""
    logging.disable(logging.CRITICAL)
    try:
        signal.alarm(deadline)
        try:
            import resource

            resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
            if sys.platform.startswith("linux"):
                hard = resource.getrlimit(resource.RLIMIT_AS)[1]
                maximum = 768 * 1024 * 1024
                limit = min(maximum, hard) if hard != resource.RLIM_INFINITY else maximum
                resource.setrlimit(resource.RLIMIT_AS, (limit, limit))
        except (ImportError, OSError, ValueError):
            if sys.platform.startswith("linux"):
                raise RuntimeError("Worker resource limits unavailable") from None
        if operation == "run":
            result = execute(
                payload["example_id"],
                payload["value"],
                live=payload["live"],
                api_key=key,
                model=payload.get("model"),
            )
        elif operation == "debate":
            result = generate_debate(
                DebateInput(motion=payload["motion"], source=payload["source"]),
                openrouter_key=key or "",
                tts_key=payload["tts_key"],
            )
        elif operation == "civic":
            result = chat(CivicInput(**payload), api_key=key or "")
        elif operation == "math":
            result = solve(MathInput(**payload), api_key=key or "")
        elif operation == "prompt_review":
            result = review(PromptInput(**payload), api_key=key or "")
        elif operation == "whybuddy_lesson":
            result = create(LessonInput(**payload), api_key=key or "")
        elif operation == "models":
            result = {"models": fetch_free_models()}
        else:
            raise ValueError("Unknown operation")
        max_bytes = 9 * 1024 * 1024 if operation == "debate" else 262144
        if len(json.dumps(result, ensure_ascii=False).encode("utf-8")) > max_bytes:
            raise ValueError("Result exceeds the output limit")
        _send_worker_result(pipe, 200, result)
    except ConfigurationError:
        message = (
            "Audio generation is not configured on the server"
            if operation == "debate"
            else "The provider is not configured on the server"
        )
        _send_worker_result(pipe, 503, {"message": message})
    except LLMError as exc:
        _send_worker_result(
            pipe, 502, {"category": exc.category, "message": "Provider operation failed"}
        )
    except (ValueError, LookupError):
        _send_worker_result(pipe, 400, {"message": "The example or input is invalid"})
    except Exception:
        _send_worker_result(pipe, 502, {"message": "The operation could not be completed"})
    finally:
        with contextlib.suppress(OSError):
            pipe.close()


def create_public_app(
    config: PublicConfig,
    *,
    store: PublicStore | None = None,
    worker: Any = _worker,
    periodic_cleanup: bool = True,
) -> FastAPI:
    if not hasattr(signal, "SIGALRM"):
        raise RuntimeError("Public mode requires POSIX worker deadlines")
    store = store or PublicStore(config.session_secret, config.limits)

    @contextlib.asynccontextmanager
    async def lifespan(_app: FastAPI) -> Any:
        async def clean_expired() -> None:
            while True:
                await asyncio.sleep(60)
                with contextlib.suppress(Exception):
                    await asyncio.to_thread(store.cleanup)

        task = asyncio.create_task(clean_expired()) if periodic_cleanup else None
        try:
            yield
        finally:
            if task is not None:
                task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await task

    app = FastAPI(
        title="Applied AI public playground",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        lifespan=lifespan,
    )
    app.mount("/static", StaticFiles(directory=FRONTEND), name="static")
    allowed_origins = (config.origin, *config.additional_origins)
    origins_by_host = {urlsplit(origin).netloc.lower(): origin for origin in allowed_origins}

    @app.middleware("http")
    async def boundary(request: Request, call_next: Any) -> Any:
        rejected = None
        expected_origin = origins_by_host.get(request.headers.get("host", "").lower())
        if expected_origin is None:
            rejected = JSONResponse({"detail": "Invalid host"}, status_code=400)
        elif request.method in {"POST", "PUT", "PATCH", "DELETE"}:
            if request.headers.get("origin") != expected_origin:
                rejected = JSONResponse({"detail": "Invalid origin"}, status_code=403)
            else:
                try:
                    length = int(request.headers.get("content-length", "-1"))
                except ValueError:
                    length = -1
                if length < 0 or length > 4096 or request.headers.get("transfer-encoding"):
                    rejected = JSONResponse({"detail": "Invalid request size"}, status_code=413)
        response = rejected if rejected is not None else await call_next(request)
        # Renew only a successfully authenticated request. Older signed tokens
        # remain valid until expiry because there is no shared revocation state.
        session_id = getattr(request.state, "renew_session_id", None)
        if session_id and response.status_code < 400 and request.url.path != "/api/session/end":
            response.headers["X-Session-Token"] = store.refresh_session(session_id)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Cache-Control"] = "no-store"
        response.headers["Content-Security-Policy"] = (
            "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; "
            "img-src 'self' data: blob:; media-src 'self' blob:; font-src 'self'; base-uri 'none'; form-action 'none'; "
            "frame-ancestors 'none'"
        )
        return response

    @app.exception_handler(SessionInvalid)
    async def invalid_session(_request: Request, _exc: SessionInvalid) -> JSONResponse:
        return JSONResponse({"detail": "Session expired"}, status_code=401)

    @app.exception_handler(LimitReached)
    async def limited(_request: Request, _exc: LimitReached) -> JSONResponse:
        return JSONResponse({"detail": "Usage limit reached; try again later"}, status_code=429)

    @app.exception_handler(JobCancelled)
    async def cancelled_before_start(_request: Request, _exc: JobCancelled) -> JSONResponse:
        return JSONResponse({"detail": "Operation cancelled"}, status_code=409)

    def token(request: Request) -> str:
        value = request.headers.get("authorization", "")
        if not value.startswith("Bearer "):
            raise SessionInvalid
        return value[7:]

    async def authorized(
        request: Request, *, touch: bool = False, count: bool = True
    ) -> tuple[str, dict[str, int]]:
        secret = token(request)
        quota = await asyncio.to_thread(store.authorize, secret, touch=touch, count=count)
        request.state.renew_session_id = store.session_id(secret)
        return secret, quota

    async def perform(
        request: Request,
        operation: str,
        payload: dict[str, Any],
        *,
        units: int = 1,
        key: str | None = None,
        job_seconds: int | None = None,
    ) -> tuple[Any, dict[str, int]]:
        secret, _ = await authorized(request)
        job_id = request.headers.get("x-job-id", "")
        if not re.fullmatch(r"[A-Za-z0-9_-]{20,64}", job_id):
            raise HTTPException(400, detail="A valid job ID is required")
        options = {"job_id": job_id}
        if job_seconds is not None:
            options["job_seconds"] = job_seconds
        job = await asyncio.to_thread(store.admit, secret, units, **options)
        ctx = multiprocessing.get_context("spawn")
        read, write = ctx.Pipe(duplex=False)
        process = ctx.Process(
            target=worker,
            args=(write, operation, payload, key, job_seconds or config.limits.job_seconds),
            daemon=True,
        )
        started = False
        try:
            process.start()
            started = True
            write.close()
            while True:
                if await request.is_disconnected() or not await asyncio.to_thread(
                    store.active, secret, job
                ):
                    raise HTTPException(409, detail="Operation cancelled or session expired")
                if read.poll():
                    try:
                        status, result = read.recv()
                    except EOFError as exc:
                        raise HTTPException(502, detail="Worker stopped unexpectedly") from exc
                    # Never release or return a result while the worker remains alive.
                    await asyncio.to_thread(process.join, 1)
                    if process.is_alive():
                        raise HTTPException(502, detail="Worker did not stop")
                    if not await asyncio.to_thread(store.finish, secret, job):
                        raise HTTPException(409, detail="Operation cancelled or session expired")
                    if status != 200:
                        raise HTTPException(status, detail=result)
                    quota = await asyncio.to_thread(store.quota_for_job, secret, job)
                    return result, quota
                if not process.is_alive():
                    raise HTTPException(502, detail="Worker stopped unexpectedly")
                await asyncio.sleep(0.2)
        finally:
            write.close()
            if started:
                if process.is_alive():
                    process.terminate()
                    await asyncio.to_thread(process.join, 2)
                if process.is_alive():
                    process.kill()
                    await asyncio.to_thread(process.join, 2)
                if not process.is_alive():
                    with contextlib.suppress(Exception):
                        await asyncio.to_thread(store.release, secret, job)
                process.close() if not process.is_alive() else None
            else:
                with contextlib.suppress(Exception):
                    await asyncio.to_thread(store.release, secret, job)
            read.close()

    @app.get("/")
    def index() -> FileResponse:
        return FileResponse(FRONTEND / "index.html")

    @app.get("/api/mode")
    def mode() -> dict[str, str]:
        return {"mode": "public"}

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/api/session")
    async def new_session() -> dict[str, str]:
        return {"token": await asyncio.to_thread(store.create_session)}

    @app.post("/api/activity")
    async def activity(request: Request) -> dict[str, str]:
        await authorized(request, touch=True)
        return {"status": "ok"}

    @app.post("/api/session/end")
    async def end_session(request: Request) -> dict[str, str]:
        secret, _ = await authorized(request, count=False)
        await asyncio.to_thread(store.end_session, secret)
        return {"status": "ended"}

    @app.post("/api/cancel")
    async def cancel(request: Request) -> dict[str, str]:
        secret, _ = await authorized(request, count=False)
        job = request.headers.get("x-job-id", "")
        if not re.fullmatch(r"[A-Za-z0-9_-]{20,64}", job):
            raise HTTPException(400, detail="A valid job ID is required")
        await asyncio.to_thread(store.cancel, secret, job)
        return {"status": "cancelling"}

    @app.get("/api/settings")
    async def settings(request: Request) -> dict[str, Any]:
        _, quota = await authorized(request)
        return {
            "mode": "public-playground",
            "live_enabled": True,
            "auth_required": False,
            "sandbox_enabled": False,
            "quotas": quota,
            "quota_scope": "instance",
            "cancellation": "best-effort",
        }

    @app.get("/api/sdk/download")
    async def download_sdk(request: Request) -> Response:
        await authorized(request, count=False)
        return Response(
            await asyncio.to_thread(build_sdk_zip),
            media_type="application/zip",
            headers={"Content-Disposition": 'attachment; filename="applied-ai-sdk.zip"'},
        )

    @app.get("/api/catalog")
    async def catalog(request: Request) -> dict[str, Any]:
        await authorized(request)
        return {
            "patterns": await asyncio.to_thread(discover_patterns),
            "sdk_modules": await asyncio.to_thread(discover_sdk_modules),
            "examples": [e.__dict__ for e in EXAMPLES],
        }

    @app.get("/api/case-studies/overviews")
    async def case_study_overviews(request: Request) -> dict[str, Any]:
        await authorized(request)
        return {"overviews": await asyncio.to_thread(discover_case_study_overviews)}

    @app.get("/api/case-studies/sources")
    async def case_study_sources(request: Request) -> dict[str, Any]:
        await authorized(request)
        return {
            "case_studies": await asyncio.to_thread(discover_case_study_sources),
            "runtime": await asyncio.to_thread(discover_case_runtime_sources),
        }

    @app.get("/api/case-studies/math-problems")
    async def case_math_problems(request: Request) -> dict[str, Any]:
        await authorized(request)
        return {"problems": await asyncio.to_thread(discover_math_practice)}

    @app.get("/api/case-studies/media/{media_id}")
    async def case_media(media_id: str, request: Request) -> FileResponse:
        await authorized(request)
        try:
            return FileResponse(case_media_path(media_id))
        except LookupError:
            raise HTTPException(404, detail="Case-study media not found") from None

    @app.get("/api/free-models")
    async def free_models(request: Request) -> dict[str, Any]:
        result, _ = await perform(request, "models", {})
        if not isinstance(result, dict):
            raise HTTPException(502, detail="Invalid model catalog")
        return result

    @app.get("/api/case-studies/civic-examples")
    async def civic_examples(request: Request) -> dict[str, Any]:
        await authorized(request)
        return await asyncio.to_thread(civic_chat_examples)

    @app.post("/api/case-studies/whybuddy-lesson")
    async def whybuddy_lesson(request: Request, payload: LessonInput) -> dict[str, Any]:
        key = request.headers.get("x-openrouter-key", "")
        if not key.strip() or len(key) > 512:
            raise HTTPException(400, detail="An OpenRouter API key is required")
        result, quota = await perform(
            request, "whybuddy_lesson", payload.model_dump(), units=1, key=key, job_seconds=60
        )
        return {"result": result, "quota": quota}

    @app.get("/api/case-studies/whybuddy-sample")
    async def whybuddy_sample(request: Request) -> dict[str, Any]:
        await authorized(request)
        return await asyncio.to_thread(whybuddy_sample_result)

    @app.get("/api/case-studies/prompt-sample")
    async def prompt_sample(request: Request) -> dict[str, Any]:
        await authorized(request)
        return await asyncio.to_thread(prompt_sample_result)

    @app.post("/api/case-studies/prompt-review")
    async def prompt_review(request: Request, payload: PromptInput) -> dict[str, Any]:
        key = request.headers.get("x-openrouter-key", "")
        if not key.strip() or len(key) > 512:
            raise HTTPException(400, detail="An OpenRouter API key is required")
        result, quota = await perform(
            request, "prompt_review", payload.model_dump(), units=1, key=key, job_seconds=60
        )
        return {"result": result, "quota": quota}

    @app.get("/api/case-studies/math-sample")
    async def math_sample(request: Request) -> dict[str, Any]:
        await authorized(request)
        return await asyncio.to_thread(math_sample_result)

    @app.post("/api/case-studies/math-run")
    async def math_run(request: Request, payload: MathInput) -> dict[str, Any]:
        key = request.headers.get("x-openrouter-key", "")
        if not key.strip() or len(key) > 512:
            raise HTTPException(400, detail="An OpenRouter API key is required")
        result, quota = await perform(
            request, "math", payload.model_dump(), units=4, key=key, job_seconds=120
        )
        return {"result": result, "quota": quota}

    @app.post("/api/case-studies/civic-chat")
    async def civic_chat(request: Request, payload: CivicInput) -> dict[str, Any]:
        key = request.headers.get("x-civic-key", "")
        if not key.strip() or len(key) > 512:
            raise HTTPException(400, detail="A provider API key is required")
        result, quota = await perform(
            request, "civic", payload.model_dump(), units=2, key=key, job_seconds=60
        )
        return {"result": result, "quota": quota}

    @app.post("/api/case-studies/debate")
    async def live_debate(request: Request, payload: DebateInput) -> StreamingResponse:
        model_key = request.headers.get("x-openrouter-key", "")
        tts_key = request.headers.get("x-tts-key", "")
        if any(not key.strip() or len(key) > 512 for key in (model_key, tts_key)):
            raise HTTPException(400, detail="Both OpenRouter and TTS.ai API keys are required")
        result, quota = await perform(
            request,
            "debate",
            {**payload.model_dump(), "tts_key": tts_key},
            units=14,
            key=model_key,
            job_seconds=300,
        )
        # Generated audio can exceed Vercel's non-streamed response limit.
        # Stream the same JSON contract in bounded chunks, without retaining a file.
        encoded = json.dumps({"result": result, "quota": quota}, ensure_ascii=False).encode("utf-8")

        async def chunks() -> Any:
            for offset in range(0, len(encoded), 65536):
                yield encoded[offset : offset + 65536]

        return StreamingResponse(chunks(), media_type="application/json")

    @app.post("/api/run")
    async def run(request: Request, payload: PublicRun) -> dict[str, Any]:
        key = request.headers.get("x-openrouter-key") if payload.live else None
        if payload.live and (not key or not key.strip() or len(key) > 512):
            raise HTTPException(400, detail="An OpenRouter key is required")
        result, quota = await perform(request, "run", payload.model_dump(), key=key)
        return {"result": result, "quota": quota}

    return app
