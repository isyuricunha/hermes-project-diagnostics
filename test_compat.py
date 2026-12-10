"""Offline regression checks for the installed Hermes plugin contract."""
import importlib.util
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
import tempfile
import os

spec = importlib.util.spec_from_file_location("compat_plugin", Path(__file__).with_name("__init__.py"), submodule_search_locations=[str(Path(__file__).parent)])
plugin = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = plugin
spec.loader.exec_module(plugin)

class CompatibilityTests(unittest.TestCase):
    def test_changed_lines_and_path_eligibility(self):
        self.assertEqual(plugin._changed_lines("one\ntwo\n", "one\nchanged\n"), {2})
        self.assertTrue(plugin._eligible(Path("src/main.py")))
        self.assertFalse(plugin._eligible(Path("node_modules/main.js")))
        self.assertFalse(plugin._eligible(Path("src/file.txt")))
