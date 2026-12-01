import tempfile
import unittest
from pathlib import Path
from unittest import mock

import app as app_module
from core import llm, memory
from engines.base import Engine, EngineError


class FakeEngine(Engine):
    """A model engine that never touches the network."""

    def __init__(self, reply="Fake reply.", error=None):
        self.reply, self.error, self.calls = reply, error, []

    def chat_stream(self, messages, *, options=None, metrics=None):
        self.calls.append(messages)
        if self.error:
            raise EngineError(self.error)
        yield self.reply

    def chat(self, messages, *, response_format=None, options=None):
        self.calls.append(messages)
        return '{"facts": [{"category": "skills", "value": "Docker"}]}'

    def health(self):
        pass

    def list_models(self):
        return ["fake:1b"]


class TestEngineIntegration(unittest.TestCase):
    def test_legacy_helpers_delegate_to_the_configured_engine(self):
        with mock.patch.object(llm._ENGINE, "chat_stream", return_value=iter(["one", "two"])) as stream:
            self.assertEqual(list(llm.ask_llm_stream([{"role": "user", "content": "Hi"}])), ["one", "two"])
        stream.assert_called_once()

        with mock.patch.object(llm._ENGINE, "chat", return_value="done") as chat:
            self.assertEqual(llm.ask_llm([], response_format={"type": "object"}), "done")
        chat.assert_called_once_with([], response_format={"type": "object"})

    def test_legacy_error_name_is_the_engine_error(self):
        self.assertIs(llm.OllamaError, EngineError)


class TestRoutesWithFakeEngine(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        patcher = mock.patch.object(memory, "MEMORY_FILE", str(Path(temp.name) / "memory.json"))
        patcher.start()
        self.addCleanup(patcher.stop)
        no_network = mock.patch.object(llm.requests, "post", side_effect=AssertionError("network used"))
        no_network.start()
        self.addCleanup(no_network.stop)
        self.client = app_module.app.test_client()

    def use(self, engine):
        previous = llm.set_engine(engine)
        self.addCleanup(llm.set_engine, previous)
        return engine

    def test_set_engine_returns_the_previous_engine(self):
        original = llm.get_engine()
        fake = FakeEngine()
        self.assertIs(llm.set_engine(fake), original)
        self.assertIs(llm.get_engine(), fake)
        self.assertIs(llm.set_engine(original), fake)

    def test_chat_and_suggestions_run_on_a_fake_engine(self):
        engine = self.use(FakeEngine())
        response = self.client.post("/chat", json={"message": "Explain Flask", "memory": True})
        self.assertEqual(response.get_data(as_text=True), "Fake reply.")
        response.close()
        self.assertEqual(engine.calls[0][0]["role"], "system")  # the app's real prompt reached it

        response = self.client.post(
            "/suggestions",
            json={"message": "I have been learning Docker lately", "reply": "Nice!", "memory": True},
        )
        self.assertEqual(response.get_json(), {"suggestions": [{"category": "skills", "value": "Docker"}]})

    def test_engine_errors_reach_the_user_as_json(self):
        self.use(FakeEngine(error="Fake engine is down."))
        response = self.client.post("/chat", json={"message": "Explain Flask", "memory": True})
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.get_json(), {"error": "Fake engine is down."})

    def test_a_model_picked_in_the_dropdown_also_uses_the_fake_engine(self):
        # A per-request model used to create a new OllamaEngine, bypassing set_engine().
        engine = self.use(FakeEngine(reply="From the fake engine."))
        response = self.client.post("/chat", json={"message": "Explain Flask", "memory": True, "model": "fake:1b"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_data(as_text=True), "From the fake engine.")
        response.close()
        self.assertEqual(len(engine.calls), 1)


if __name__ == "__main__":
    unittest.main()
