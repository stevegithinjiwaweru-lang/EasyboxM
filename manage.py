#!/usr/bin/env python
"""Django's command-line utility for administrative tasks."""
import os
import sys

from config.environment import load_environment


def main():
    """Run administrative tasks."""
    email_backend_was_provided = "EMAIL_BACKEND" in os.environ
    load_environment()
    if (
        len(sys.argv) > 1
        and sys.argv[1] == "test"
        and not email_backend_was_provided
    ):
        os.environ["EMAIL_BACKEND"] = (
            "django.core.mail.backends.locmem.EmailBackend"
        )
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "Couldn't import Django. Are you sure it's installed and "
            "available on your PYTHONPATH environment variable? Did you "
            "forget to activate a virtual environment?"
        ) from exc
    execute_from_command_line(sys.argv)


if __name__ == '__main__':
    main()
