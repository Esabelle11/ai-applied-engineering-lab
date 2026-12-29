"""Explicit, fail-closed configuration for the public Vercel preview.

The backend and Vercel runtime must be verified together before public launch.
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

import psycopg
from psycopg.conninfo import conninfo_to_dict, make_conninfo

from .public_app import PublicConfig, create_public_app


def create_vercel_app():
    """Load preview settings from server-only environment variables."""
    dsn = os.environ.get("PLAYGROUND_DATABASE_URL", "").strip()
    origin = os.environ.get("PLAYGROUND_PUBLIC_ORIGIN", "").strip()
    if not origin and os.environ.get("VERCEL_ENV") == "preview":
        deployment_host = os.environ.get("VERCEL_URL", "").strip()
        if deployment_host:
            origin = f"https://{deployment_host}"
    ca = os.environ.get("PLAYGROUND_DATABASE_CA_PEM", "").strip()
    if not dsn or not origin or not ca:
        raise RuntimeError("Public playground database, origin, and CA must be configured")
    if "-----BEGIN CERTIFICATE-----" not in ca or "-----END CERTIFICATE-----" not in ca:
        raise RuntimeError("Public playground database CA certificate is invalid")
    try:
        params = conninfo_to_dict(dsn)
        if params.get("sslmode") != "verify-full":
            raise ValueError("Verified database TLS is required")
        fd, name = tempfile.mkstemp(prefix="playground-db-ca-", suffix=".crt")
        try:
            with os.fdopen(fd, "w", encoding="ascii") as stream:
                stream.write(ca + "\n")
            params["sslrootcert"] = name
            config = PublicConfig(database_url=make_conninfo(**params), origin=origin)
            return create_public_app(config, periodic_cleanup=False)
        except Exception:
            Path(name).unlink(missing_ok=True)
            raise
    except (ValueError, OSError, UnicodeError, psycopg.Error):
        raise RuntimeError(
            "Public playground configuration or database connection failed"
        ) from None
