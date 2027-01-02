"""Database-free public Vercel entrypoint."""

from __future__ import annotations

import os
import re

from .public_app import PublicConfig, create_public_app


def create_vercel_app():
    """Load the signing secret and allowed origins from environment variables."""
    secret = os.environ.get("PLAYGROUND_SESSION_SECRET", "").strip()
    origin = os.environ.get("PLAYGROUND_PUBLIC_ORIGIN", "").strip()
    deployment_origin = ""
    if os.environ.get("VERCEL_ENV") in {"preview", "production"}:
        host = os.environ.get("VERCEL_URL", "").strip().lower()
        if host:
            if not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.vercel\.app", host):
                raise RuntimeError("Vercel deployment hostname is invalid")
            deployment_origin = f"https://{host}"
    if not origin and os.environ.get("VERCEL_ENV") == "preview":
        origin = deployment_origin
    if not origin or len(secret.encode("utf-8")) < 32:
        raise RuntimeError(
            "Configure the public origin and a random session secret of at least 32 bytes"
        )
    try:
        config = PublicConfig(
            session_secret=secret.encode("utf-8"),
            origin=origin,
            additional_origins=(deployment_origin,) if deployment_origin else (),
        )
    except ValueError:
        raise RuntimeError("Invalid public playground configuration") from None
    return create_public_app(config, periodic_cleanup=False)
