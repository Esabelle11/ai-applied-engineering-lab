"""Explicit, fail-closed configuration for the public Vercel preview.

The backend and Vercel runtime must be verified together before public launch.
"""

from __future__ import annotations

import os
import re
import tempfile
from pathlib import Path

import psycopg
from psycopg.conninfo import conninfo_to_dict, make_conninfo

from .public_app import PublicConfig, create_public_app


def create_vercel_app():
    """Load preview settings from server-only environment variables."""
    dsn = os.environ.get("PLAYGROUND_DATABASE_URL", "").strip()
    origin = os.environ.get("PLAYGROUND_PUBLIC_ORIGIN", "").strip()
    deployment_origin = ""
    if os.environ.get("VERCEL_ENV") in {"preview", "production"}:
        deployment_host = os.environ.get("VERCEL_URL", "").strip().lower()
        if deployment_host:
            if not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.vercel\.app", deployment_host):
                raise RuntimeError("Vercel deployment hostname is invalid")
            deployment_origin = f"https://{deployment_host}"
    if not origin and os.environ.get("VERCEL_ENV") == "preview":
        origin = deployment_origin
    ca = os.environ.get("PLAYGROUND_DATABASE_CA_PEM", "").strip()
    if not dsn or not origin or not ca:
        raise RuntimeError("Public playground database, origin, and CA must be configured")
    if "-----BEGIN CERTIFICATE-----" not in ca or "-----END CERTIFICATE-----" not in ca:
        raise RuntimeError("Public playground database CA certificate is invalid")
    try:
        params = conninfo_to_dict(dsn)
    except psycopg.Error:
        raise RuntimeError(
            "PLAYGROUND_DATABASE_URL is not a valid PostgreSQL connection string"
        ) from None
    if params.get("sslmode") != "verify-full":
        raise RuntimeError("PLAYGROUND_DATABASE_URL must specify sslmode=verify-full")
    try:
        fd, name = tempfile.mkstemp(prefix="playground-db-ca-", suffix=".crt")
        try:
            with os.fdopen(fd, "w", encoding="ascii") as stream:
                stream.write(ca + "\n")
            params["sslrootcert"] = name
            try:
                config = PublicConfig(
                    database_url=make_conninfo(**params),
                    origin=origin,
                    additional_origins=(deployment_origin,) if deployment_origin else (),
                )
            except ValueError:
                raise RuntimeError("Public origin or PostgreSQL host is invalid") from None
            try:
                return create_public_app(config, periodic_cleanup=False)
            except psycopg.Error:
                raise RuntimeError(
                    "PostgreSQL connection or database initialization failed"
                ) from None
        except Exception:
            Path(name).unlink(missing_ok=True)
            raise
    except (OSError, UnicodeError):
        raise RuntimeError("Could not prepare the PostgreSQL CA certificate") from None
