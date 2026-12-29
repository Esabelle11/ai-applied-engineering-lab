"""Vercel ASGI entrypoint for the public playground preview."""

from apps.playground.backend.vercel_entrypoint import create_vercel_app

app = create_vercel_app()
