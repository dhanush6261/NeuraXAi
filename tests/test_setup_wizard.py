"""Tests for v1.1.0 First-Run Setup Wizard endpoint and UI contract."""

import pathlib
import unittest
from unittest.mock import patch

import app as neurax_app
from core import config
from core.llm import OllamaError


class SetupWizardTests(unittest.TestCase):
    def setUp(self):
        self.client = neurax_app.app.test_client()

    def test_setup_status_recommends_tiny_model_when_offline_and_low_ram(self):
        with (
            patch("app.system_info", return_value={"ram_gb": 8.0, "cpu_cores": 4}),
            patch("app.list_models", side_effect=OllamaError("offline")),
            patch.object(config, "CLOUD_ENABLED", False),
        ):
            resp = self.client.get("/setup/status")
            self.assertEqual(resp.status_code, 200)
            data = resp.get_json()
            self.assertTrue(data["needs_setup"])
            self.assertFalse(data["ollama_ready"])
            self.assertEqual(data["recommended_tiny_model"], "qwen2.5:1.5b")

    def test_setup_status_is_ready_when_ollama_has_models(self):
        with (
            patch("app.system_info", return_value={"ram_gb": 16.0, "cpu_cores": 8}),
            patch("app.list_models", return_value=[{"name": "phi3:mini"}]),
        ):
            resp = self.client.get("/setup/status")
            self.assertEqual(resp.status_code, 200)
            data = resp.get_json()
            self.assertFalse(data["needs_setup"])
            self.assertTrue(data["ollama_ready"])

    def test_frontend_setup_wizard_contract(self):
        html = pathlib.Path("web/templates/index.html").read_text(encoding="utf-8")
        js = pathlib.Path("web/static/app.js").read_text(encoding="utf-8")
        self.assertIn('id="setup-wizard"', html)
        self.assertIn("/setup/status", js)


if __name__ == "__main__":
    unittest.main()
