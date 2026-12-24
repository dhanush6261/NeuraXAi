"""Tests for Windows .exe packaging script and frozen resource path resolution."""

import os
import pathlib
import sys
import unittest
from unittest.mock import patch

import app as neurax_app


class PackagingTests(unittest.TestCase):
    def test_resource_path_uses_meipass_when_frozen(self):
        self.assertEqual(neurax_app._resource_path("web/templates"), "web/templates")
        with patch.object(sys, "_MEIPASS", "C:\\bundle", create=True):
            self.assertEqual(
                neurax_app._resource_path("web/templates"),
                os.path.join("C:\\bundle", "web/templates"),
            )

    def test_build_exe_script_exists_and_bundles_web_assets(self):
        script = pathlib.Path("scripts/build_exe.ps1").read_text(encoding="utf-8")
        self.assertIn("desktop.py", script)
        self.assertIn("web/templates;web/templates", script)
        self.assertIn("web/static;web/static", script)


if __name__ == "__main__":
    unittest.main()
