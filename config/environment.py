"""Load local environment configuration without overriding process settings."""

import os
from pathlib import Path


def load_environment() -> None:
    """Load simple KEY=VALUE entries from the project .env file.

    Deployment-provided environment variables always take precedence. This keeps
    production configuration injectable while making local SMTP configuration
    available to Django's command, WSGI, and ASGI entry points.
    """

    environment_file = Path(__file__).resolve().parent.parent / ".env"
    if not environment_file.is_file():
        return

    for raw_line in environment_file.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if not key:
            continue
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {'"', "'"}:
            value = value[1:-1]
        os.environ.setdefault(key, value)
