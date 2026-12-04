import unittest
from unittest import mock

import app as app_module
from core import config
from engines.model_router import choose_model


ROUTES = {
    "code": "qwen2.5-coder:3b",
    "telugu": "qwen3.5:4b",
    "default": "phi3:mini",
}
INSTALLED = set(ROUTES.values())


class TestRoutingRules(unittest.TestCase):
    def test_shipped_routes_all_select_the_best_verified_model(self):
        candidates = {
            "code": config.ROUTING_CODE_MODEL,
            "telugu": config.ROUTING_TELUGU_MODEL,
            "default": config.ROUTING_DEFAULT_MODEL,
        }
        installed = {"phi3:mini", "qwen3.5:4b"}
        self.assertEqual(choose_model("Write a Python function", "english", candidates, installed), "qwen3.5:4b")
        self.assertEqual(choose_model("తెలుగులో వివరించు", "telugu", candidates, installed), "qwen3.5:4b")
        self.assertEqual(choose_model("Explain gravity", "english", candidates, installed), "qwen3.5:4b")

    def test_code_beats_language(self):
        self.assertEqual(
            choose_model("Python function rayandi", "telugu", ROUTES, INSTALLED),
            "qwen2.5-coder:3b",
        )

    def test_telugu_uses_multilingual_target(self):
        self.assertEqual(choose_model("తెలుగులో వివరించు", "telugu", ROUTES, INSTALLED), "qwen3.5:4b")

    def test_default_uses_general_target(self):
        self.assertEqual(choose_model("Explain gravity", "english", ROUTES, INSTALLED), "phi3:mini")

    def test_uninstalled_target_falls_back_to_normal_default(self):
        self.assertIsNone(choose_model("Write code", "english", ROUTES, {"phi3:mini"}))


class TestRoutingChatIntegration(unittest.TestCase):
    def setUp(self):
        self.client = app_module.app.test_client()

    @staticmethod
    def _selection(name):
        return {"name": name, "context_tokens": 4096, "options": {"num_ctx": 4096, "temperature": 0.0}}

    def test_auto_code_route_is_forwarded_when_enabled(self):
        with mock.patch.object(config, "ROUTING_ENABLED", True), \
                mock.patch.object(app_module, "list_models", return_value=[{"name": name} for name in INSTALLED]), \
                mock.patch.object(app_module, "resolve_model", side_effect=self._selection), \
                mock.patch.object(app_module, "ask_llm_stream", return_value=iter(["ok"])) as stream:
            response = self.client.post("/chat", json={"message": "Write a Python function", "memory": False})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(stream.call_args.kwargs["model"], "qwen3.5:4b")

    def test_manual_choice_overrides_auto_route(self):
        with mock.patch.object(config, "ROUTING_ENABLED", True), \
                mock.patch.object(app_module, "resolve_model", side_effect=self._selection), \
                mock.patch.object(app_module, "ask_llm_stream", return_value=iter(["ok"])) as stream:
            response = self.client.post("/chat", json={"message": "Write a Python function", "memory": False, "model": "phi3:mini"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(stream.call_args.kwargs["model"], "phi3:mini")
