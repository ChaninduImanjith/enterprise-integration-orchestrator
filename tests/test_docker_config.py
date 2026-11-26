import unittest
from pathlib import Path


class TestDockerConfig(unittest.TestCase):
    def test_dockerignore_excludes_sensitive_and_cache_paths(self):
        content = Path(".dockerignore").read_text(encoding="utf-8")
        for entry in ("venv/", ".git/", ".env", "*.db"):
            self.assertIn(entry, content)

    def test_dockerfile_uses_non_root_user_and_healthcheck(self):
        content = Path("Dockerfile").read_text(encoding="utf-8")
        self.assertIn("USER appuser", content)
        self.assertIn("HEALTHCHECK", content)
