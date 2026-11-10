import os
import subprocess
import sys

from django.test import SimpleTestCase
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent.parent


class SettingsSecurityTests(SimpleTestCase):
    def run_settings(self, **environment):
        env = os.environ.copy()
        for key in ("DJANGO_DEBUG", "DJANGO_SECRET_KEY", "DJANGO_ALLOWED_HOSTS"):
            env.pop(key, None)
        env.update(environment)
        return subprocess.run(
            [
                sys.executable,
                "-c",
                "import config.settings; print(config.settings.DEBUG)",
            ],
            cwd=str(PROJECT_ROOT),
            env=env,
            capture_output=True,
            text=True,
        )

    def test_production_debug_defaults_to_false(self):
        result = self.run_settings(
            DJANGO_SECRET_KEY="s" * 50,
            DJANGO_ALLOWED_HOSTS="localhost",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "False")

    def test_development_mode_requires_and_accepts_explicit_true(self):
        result = self.run_settings(DJANGO_DEBUG="True")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip().splitlines()[-1], "True")

    def test_invalid_debug_and_production_secrets_fail_configuration(self):
        invalid_debug = self.run_settings(DJANGO_DEBUG="sometimes")
        self.assertNotEqual(invalid_debug.returncode, 0)
        weak_secret = self.run_settings(
            DJANGO_SECRET_KEY="short",
            DJANGO_ALLOWED_HOSTS="localhost",
        )
        self.assertNotEqual(weak_secret.returncode, 0)

    def test_production_requires_hosts_and_rejects_wildcard(self):
        missing_hosts = self.run_settings(DJANGO_SECRET_KEY="s" * 50)
        self.assertNotEqual(missing_hosts.returncode, 0)
        wildcard_host = self.run_settings(
            DJANGO_SECRET_KEY="s" * 50,
            DJANGO_ALLOWED_HOSTS="*",
        )
        self.assertNotEqual(wildcard_host.returncode, 0)
