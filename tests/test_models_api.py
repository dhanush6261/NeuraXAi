import tempfile
import unittest
from pathlib import Path
from unittest import mock

import app as app_module
from core import config, memory
from core.tokens import message_tokens


class TestModelsAPI(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        patcher = mock.patch.object(memory, "MEMORY_FILE", str(Path(temp.name) / "memory.json"))
        patcher.start()
        self.addCleanup(patcher.stop)
        self.client = app_module.app.test_client()

    def test_models_returns_installed_registry_entries(self):
        with mock.patch.object(app_module, "list_models", return_value=[{"name":"phi3:mini","purpose":"general","options":{}}]):
            response = self.client.get("/models")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["models"][0]["name"], "phi3:mini")

    def test_chat_rejects_uninstalled_requested_model(self):
        with mock.patch.object(app_module, "resolve_model", return_value=None):
            response = self.client.post("/chat", json={"message":"Explain Python", "model":"missing:latest"})
        self.assertEqual(response.status_code, 400)
        self.assertIn("not installed", response.get_json()["error"])

    def test_chat_forwards_selected_model_and_options(self):
        selected={"name":"phi3:mini","options":{"num_ctx":4096,"temperature":0.7}}
        with mock.patch.object(app_module, "resolve_model", return_value=selected), mock.patch.object(app_module, "ask_llm_stream", return_value=iter(["ok"])) as stream:
            response=self.client.post("/chat", json={"message":"Explain Python", "memory":False, "model":"phi3:mini"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(stream.call_args.kwargs["model"], "phi3:mini")
        self.assertEqual(stream.call_args.kwargs["options"], selected["options"])

    def test_history_budget_follows_the_selected_models_window(self):
        history = []
        for number in range(150):
            history += [{"role": "user", "content": f"question {number} about python loops and lists"},
                        {"role": "assistant", "content": f"answer {number} with a short explanation of loops"}]
        sent = {}
        def capture(messages, **kwargs):
            sent[kwargs.get("model")] = messages
            return iter(["ok"])
        models = {"phi3:mini": 4096, "qwen3.5:4b": 8192}
        def resolve(name):
            return {"name": name, "context_tokens": models[name], "options": {"num_ctx": models[name]}}
        with mock.patch.object(config, "NUM_CTX", 8192), mock.patch.object(config, "CONTEXT_TOKENS", config.context_budget(8192)), \
                mock.patch.object(app_module, "get_session_messages", return_value=history), \
                mock.patch.object(app_module, "resolve_model", side_effect=resolve), \
                mock.patch.object(app_module, "ask_llm_stream", side_effect=capture):
            for name in models:
                response = self.client.post("/chat", json={"message": "Explain Python", "memory": True, "model": name})
                response.get_data(); response.close()
        for name, window in models.items():
            with self.subTest(model=name):
                used = sum(message_tokens(message) for message in sent[name])
                self.assertLessEqual(used, config.context_budget(window))
        # The larger window keeps more history than the 4k model.
        self.assertGreater(len(sent["qwen3.5:4b"]), len(sent["phi3:mini"]))
