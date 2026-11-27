import importlib.util
import unittest
from pathlib import Path


class TestScripts(unittest.TestCase):
    def _load_module(self, script_path: str):
        path = Path(script_path)
        self.assertTrue(path.exists(), f"Missing script: {script_path}")
        spec = importlib.util.spec_from_file_location(path.stem, path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def test_verify_e2e_imports_cleanly(self):
        mod = self._load_module("scripts/verify_e2e.py")
        self.assertTrue(callable(mod.main))

    def test_smoke_load_imports_cleanly(self):
        mod = self._load_module("scripts/smoke_load.py")
        self.assertTrue(callable(mod.run_smoke_load))
