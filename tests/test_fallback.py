import tempfile
import unittest
from pathlib import Path
from unittest import mock

import app as app_module
from core import config, memory
from core.llm import OllamaError
from engines.model_router import first_token_with_fallback


class TestModelFallback(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        patcher = mock.patch.object(memory, "MEMORY_FILE", str(Path(temp.name) / "memory.json"))
        patcher.start()
        self.addCleanup(patcher.stop)
        self.client = app_module.app.test_client()

    def test_health_reports_reachable_default_model(self):
        with mock.patch.object(app_module, "list_models", return_value=[{"name": "phi3:mini"}]):
            response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), {"reachable": True, "model": "phi3:mini", "installed": True})

    def test_health_reports_missing_default_model(self):
        with mock.patch.object(app_module, "list_models", return_value=[]):
            response = self.client.get("/health")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.get_json()["installed"], False)

    def test_fallback_retries_before_first_token_and_names_model(self):
        def primary():
            raise OllamaError("Model unavailable")
            yield ""

        first, stream, used = first_token_with_fallback(primary(), lambda: iter(["fallback answer"]), "phi3:mini")
        self.assertEqual((first, list(stream), used), ("fallback answer", [], "phi3:mini"))

    def test_fallback_never_replaces_started_response(self):
        def primary():
            yield "primary answer"
            raise OllamaError("late failure")

        first, stream, used = first_token_with_fallback(primary(), lambda: iter(["fallback"]), "phi3:mini")
        self.assertEqual((first, used), ("primary answer", None))
        with self.assertRaisesRegex(OllamaError, "late failure"):
            list(stream)

    def test_chat_uses_fallback_before_first_token(self):
        def fail():
            raise OllamaError("primary unavailable")
            yield ""

        with mock.patch.object(config, "FALLBACK_MODEL", "phi3:mini"), \
                mock.patch.object(config, "MODEL", "missing:latest"), \
                mock.patch.object(app_module, "resolve_model", return_value={"options": {}}), \
                mock.patch.object(app_module, "ask_llm_stream", side_effect=[fail(), iter(["ok"])]):
            response = self.client.post("/chat", json={"message": "Explain Python", "memory": False})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["X-NeuraXAi-Fallback-Model"], "phi3:mini")
        self.assertEqual(response.get_data(as_text=True), "ok")

    def test_empty_model_reply_is_not_a_crash(self):
        # Before: next() without a default raised StopIteration -> HTTP 500.
        def empty(*args, **kwargs):
            return iter(())
        with mock.patch.object(app_module, "ask_llm_stream", side_effect=empty) as stream:
            response = self.client.post("/chat", json={"message": "Explain Flask", "memory": False})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.get_data(as_text=True), "")
        stream.assert_called_once()  # an empty reply is not a failure, so no fallback
        self.assertEqual(first_token_with_fallback(iter(()), None, "x"), ("", mock.ANY, None))

    def test_fallback_history_fits_the_fallback_models_window(self):
        from core.tokens import message_tokens
        history = []
        for number in range(200):
            history += [{"role": "user", "content": f"question {number} about python loops and lists"},
                        {"role": "assistant", "content": f"answer {number} with a short explanation of loops"}]
        sent = {}

        def stream(messages, model=None, options=None):
            sent[model or config.MODEL] = messages
            if model == "qwen3.5:4b":
                raise OllamaError("primary failed")
            yield "fallback reply"

        windows = {"qwen3.5:4b": 8192, "phi3:mini": 4096, "small:1b": 2048}
        def resolve(name):
            return {"name": name, "context_tokens": windows[name], "options": {"num_ctx": windows[name]}}
        for fallback in ("phi3:mini", "small:1b"):  # the default model, and another installed model
            with self.subTest(fallback=fallback), mock.patch.object(config, "MODEL", "phi3:mini"), \
                    mock.patch.object(config, "FALLBACK_MODEL", fallback), \
                    mock.patch.object(app_module, "resolve_model", side_effect=resolve), \
                    mock.patch.object(app_module, "ask_llm_stream", side_effect=stream), \
                    mock.patch.object(app_module, "get_session_messages", return_value=history):
                sent.clear()
                response = self.client.post("/chat", json={"message": "Explain Flask", "memory": True, "model": "qwen3.5:4b"})
                self.assertEqual(response.get_data(as_text=True), "fallback reply")
                response.close()
                used = sum(message_tokens(message) for message in sent[fallback])
                self.assertLessEqual(used, config.context_budget(windows[fallback]))
                self.assertGreater(sum(message_tokens(m) for m in sent["qwen3.5:4b"]), config.context_budget(windows[fallback]))


if __name__ == "__main__":
    unittest.main()
