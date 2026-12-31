import os
import subprocess
import sys
from unittest.mock import patch

from django.test import SimpleTestCase
from django.utils.crypto import get_random_string

from config.container import server_port


class BootstrapTests(SimpleTestCase):
    def config(self, **values):
        # Use a clean interpreter without inheriting operator settings or .env.
        code = ("from unittest.mock import patch; "
                "p=patch('dotenv.load_dotenv'); p.start(); "
                "from config.settings import DEBUG; print(DEBUG)")
        env = {k: v for k, v in os.environ.items() if k not in
               {"DJANGO_ENV", "SECRET_KEY", "DEBUG", "ALLOWED_HOSTS"}}
        return subprocess.run([sys.executable, "-c", code], env={**env, **values}, text=True,
                              capture_output=True, timeout=15)

    def test_from_clean_environment_fails_closed(self):
        for key in ("", "change-me", "django-insecure-" + get_random_string(60), "x" * 64):
            proc = self.config(SECRET_KEY=key, ALLOWED_HOSTS="localhost")
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("Set a strong, unique SECRET_KEY", proc.stderr)
            if key:
                self.assertNotIn(key, proc.stderr)

    def test_explicit_production_and_local_modes(self):
        key = get_random_string(64)
        for settings, expected_debug in [
            (dict(SECRET_KEY=key, ALLOWED_HOSTS="dashboard.example"), "False"),
            (dict(DJANGO_ENV="development"), "True"),
            (dict(DJANGO_ENV="test"), "True"),
        ]:
            proc = self.config(**settings)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(proc.stdout.strip(), expected_debug)
        for extra in (dict(DEBUG="True"), dict(ALLOWED_HOSTS="*"), dict(ALLOWED_HOSTS=""),
                      dict(DJANGO_ENV="staging-ish"), dict(DEBUG="unexpected")):
            proc = self.config(**{**dict(SECRET_KEY=key, ALLOWED_HOSTS="localhost"), **extra})
            self.assertNotEqual(proc.returncode, 0)
            self.assertNotIn(key, proc.stderr)

    def test_port_has_one_validated_source_for_server_and_health(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(server_port(), 8000)
        for raw in ("1", "8765", "65535"):
            with patch.dict(os.environ, PORT=raw):
                self.assertEqual(server_port(), int(raw))
        for raw in ("", "0", "99999", "abc", "-1", "8000;foo", " 8000", "９９"):
            with patch.dict(os.environ, PORT=raw), self.assertRaises(ValueError):
                server_port()
