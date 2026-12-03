import json
import os
import subprocess
import sys

from pathlib import Path

from django.test import SimpleTestCase


PROJECT_ROOT = Path(__file__).resolve().parent.parent


class SettingsSecurityTests(SimpleTestCase):
    def run_settings(
        self,
        code="import config.settings; print(config.settings.DEBUG)",
        **environment,
    ):
        env = os.environ.copy()
        for key in (
            "DJANGO_DEBUG",
            "DJANGO_SECRET_KEY",
            "DJANGO_ALLOWED_HOSTS",
            "DB_NAME",
            "DB_USER",
            "DB_PASSWORD",
            "DB_HOST",
            "DB_PORT",
            "REDIS_URL",
            "EMAIL_BACKEND",
            "EMAIL_HOST",
            "EMAIL_PORT",
            "EMAIL_HOST_USER",
            "EMAIL_HOST_PASSWORD",
            "EMAIL_USE_TLS",
            "EMAIL_USE_SSL",
            "DEFAULT_FROM_EMAIL",
            "DELIVERY_PROOF_STORAGE_BACKEND",
            "DELIVERY_PROOF_BUCKET_NAME",
            "DELIVERY_PROOF_ENDPOINT_URL",
            "DELIVERY_PROOF_REGION",
            "DELIVERY_PROOF_ACCESS_KEY_ID",
            "DELIVERY_PROOF_SECRET_ACCESS_KEY",
        ):
            env.pop(key, None)
        env.update(environment)
        return subprocess.run(
            [
                sys.executable,
                "-c",
                code,
            ],
            cwd=str(PROJECT_ROOT),
            env=env,
            capture_output=True,
            text=True,
        )

    def run_settings_with_production_environment(self, **overrides):
        environment = {
            "DJANGO_SECRET_KEY": "s" * 50,
            "DJANGO_ALLOWED_HOSTS": "localhost",
            "DB_NAME": "easybox_test",
            "DB_USER": "easybox_user",
            "DB_PASSWORD": "test-password",
            "DB_HOST": "db.example.test",
            "DB_PORT": "5432",
            "REDIS_URL": "redis://:test-password@cache.example.test:6379/0",
            "EMAIL_HOST": "smtp.example.test",
            "EMAIL_HOST_USER": "mailer@example.test",
            "EMAIL_HOST_PASSWORD": "not-a-real-password",
            "DEFAULT_FROM_EMAIL": "no-reply@example.test",
            "DELIVERY_PROOF_STORAGE_BACKEND": "s3",
            "DELIVERY_PROOF_BUCKET_NAME": "test-only-bucket",
            "DELIVERY_PROOF_ENDPOINT_URL": "https://storage.example.test",
            "DELIVERY_PROOF_REGION": "test-region",
            "DELIVERY_PROOF_ACCESS_KEY_ID": "test-only-access-key",
            "DELIVERY_PROOF_SECRET_ACCESS_KEY": "test-only-secret-key",
        }
        environment.update(overrides)
        return self.run_settings(**environment)

    def test_production_debug_defaults_to_false(self):
        result = self.run_settings_with_production_environment()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "False")

    def test_development_uses_sqlite_database(self):
        result = self.run_settings(
            code=(
                "import json; "
                "import config.settings as settings; "
                "print(json.dumps({"
                "'engine': settings.DATABASES['default']['ENGINE'], "
                "'name': str(settings.DATABASES['default']['NAME'])"
                "}))"
            ),
            DJANGO_DEBUG="True",
            DB_NAME="unused",
            DB_USER="unused",
            DB_PASSWORD="unused",
            DB_HOST="unused",
            DB_PORT="5432",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        database = json.loads(result.stdout.strip().splitlines()[-1])
        self.assertEqual(database["engine"], "django.db.backends.sqlite3")
        self.assertEqual(
            database["name"],
            str(PROJECT_ROOT / "db.sqlite3"),
        )

    def test_production_uses_postgresql_database(self):
        result = self.run_settings_with_production_environment()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            result.stdout.strip(),
            "False",
        )

        database_result = self.run_settings_with_production_environment(
            code=(
                "import json; import config.settings as settings; "
                "print(json.dumps(settings.DATABASES['default']))"
            )
        )
        self.assertEqual(database_result.returncode, 0, database_result.stderr)
        database = json.loads(database_result.stdout.strip().splitlines()[-1])
        self.assertEqual(database["ENGINE"], "django.db.backends.postgresql")
        self.assertEqual(database["NAME"], "easybox_test")
        self.assertEqual(database["USER"], "easybox_user")
        self.assertEqual(database["PASSWORD"], "test-password")
        self.assertEqual(database["HOST"], "db.example.test")
        self.assertEqual(database["PORT"], 5432)

    def test_production_requires_all_postgresql_environment_variables(self):
        database_variables = (
            "DB_NAME",
            "DB_USER",
            "DB_PASSWORD",
            "DB_HOST",
            "DB_PORT",
        )
        for missing_variable in database_variables:
            with self.subTest(missing_variable=missing_variable):
                result = self.run_settings_with_production_environment(
                    **{missing_variable: ""}
                )
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(missing_variable, result.stderr)
                self.assertIn(
                    "required when DJANGO_DEBUG is disabled",
                    result.stderr,
                )

    def test_production_rejects_invalid_postgresql_port(self):
        result = self.run_settings_with_production_environment(DB_PORT="not-a-port")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("DB_PORT must be an integer", result.stderr)

    def test_production_requires_secret_key(self):
        result = self.run_settings_with_production_environment(
            DJANGO_SECRET_KEY=""
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(
            "DJANGO_SECRET_KEY must be configured",
            result.stderr,
        )

    def test_production_requires_delivery_proof_storage_configuration(self):
        storage_variables = (
            "DELIVERY_PROOF_BUCKET_NAME",
            "DELIVERY_PROOF_ENDPOINT_URL",
            "DELIVERY_PROOF_REGION",
            "DELIVERY_PROOF_ACCESS_KEY_ID",
            "DELIVERY_PROOF_SECRET_ACCESS_KEY",
        )
        for missing_variable in storage_variables:
            with self.subTest(missing_variable=missing_variable):
                result = self.run_settings_with_production_environment(
                    **{missing_variable: ""}
                )
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(missing_variable, result.stderr)

    def test_production_rejects_local_delivery_proof_storage(self):
        result = self.run_settings_with_production_environment(
            DELIVERY_PROOF_STORAGE_BACKEND="local"
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(
            "must be 's3' in production",
            result.stderr,
        )

    def test_production_requires_https_delivery_proof_endpoint(self):
        result = self.run_settings_with_production_environment(
            DELIVERY_PROOF_ENDPOINT_URL="http://storage.example.test"
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(
            "DELIVERY_PROOF_ENDPOINT_URL must use HTTPS",
            result.stderr,
        )

    def test_development_uses_locmem_cache(self):
        result = self.run_settings(
            code=(
                "import config.settings as settings; "
                "print(settings.CACHES['default']['BACKEND'])"
            ),
            DJANGO_DEBUG="True",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            result.stdout.strip().splitlines()[-1],
            "django.core.cache.backends.locmem.LocMemCache",
        )

    def test_production_uses_builtin_redis_cache(self):
        result = self.run_settings_with_production_environment(
            code=(
                "import json; import config.settings as settings; "
                "print(json.dumps(settings.CACHES['default']))"
            )
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            json.loads(result.stdout.strip().splitlines()[-1]),
            {
                "BACKEND": "django.core.cache.backends.redis.RedisCache",
                "LOCATION": "redis://:test-password@cache.example.test:6379/0",
            },
        )

    def test_production_requires_redis_url(self):
        result = self.run_settings_with_production_environment(REDIS_URL="")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(
            "REDIS_URL must be configured when DJANGO_DEBUG is disabled",
            result.stderr,
        )

    def test_production_rejects_invalid_redis_url_without_exposing_credentials(self):
        secret = "redis-url-secret"
        result = self.run_settings_with_production_environment(
            REDIS_URL=f"redis://:{secret}@cache.example.test:invalid/0"
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("REDIS_URL must be a valid Redis connection URL", result.stderr)
        self.assertNotIn(secret, result.stderr)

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
            EMAIL_HOST="smtp.example.test",
            EMAIL_HOST_USER="mailer@example.test",
            EMAIL_HOST_PASSWORD="not-a-real-password",
        )
        self.assertNotEqual(weak_secret.returncode, 0)

    def test_production_requires_hosts_and_rejects_wildcard(self):
        missing_hosts = self.run_settings(
            DJANGO_SECRET_KEY="s" * 50,
            EMAIL_HOST="smtp.example.test",
            EMAIL_HOST_USER="mailer@example.test",
            EMAIL_HOST_PASSWORD="not-a-real-password",
        )
        self.assertNotEqual(missing_hosts.returncode, 0)
        missing_email_host = self.run_settings(
            DJANGO_SECRET_KEY="s" * 50,
            DJANGO_ALLOWED_HOSTS="localhost",
        )
        self.assertNotEqual(missing_email_host.returncode, 0)
        wildcard_host = self.run_settings(
            DJANGO_SECRET_KEY="s" * 50,
            DJANGO_ALLOWED_HOSTS="*",
            EMAIL_HOST="smtp.example.test",
            EMAIL_HOST_USER="mailer@example.test",
            EMAIL_HOST_PASSWORD="not-a-real-password",
        )
        self.assertNotEqual(wildcard_host.returncode, 0)

    def test_production_smtp_requires_credentials_and_sender(self):
        missing_credentials = self.run_settings_with_production_environment(
            EMAIL_HOST_USER="",
            EMAIL_HOST_PASSWORD="",
        )
        self.assertNotEqual(missing_credentials.returncode, 0)
        self.assertIn("EMAIL_HOST_USER and EMAIL_HOST_PASSWORD", missing_credentials.stderr)

        missing_sender = self.run_settings_with_production_environment(
            DEFAULT_FROM_EMAIL="   ",
        )
        self.assertNotEqual(missing_sender.returncode, 0)
        self.assertIn("DEFAULT_FROM_EMAIL", missing_sender.stderr)
