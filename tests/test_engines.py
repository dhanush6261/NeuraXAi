import unittest

from engines.base import Engine, EngineError


class FakeEngine(Engine):
    def chat_stream(self, messages, *, options=None):
        yield "hello"

    def chat(self, messages, *, response_format=None, options=None):
        return "hello"

    def health(self):
        return None

    def list_models(self):
        return ["fake:latest"]


class TestEngineContract(unittest.TestCase):
    def test_incomplete_engine_cannot_be_created(self):
        class Incomplete(Engine):
            pass

        with self.assertRaises(TypeError):
            Incomplete()

    def test_fake_engine_has_the_provider_neutral_contract(self):
        engine = FakeEngine()
        self.assertEqual(list(engine.chat_stream([{"role": "user", "content": "Hi"}])), ["hello"])
        self.assertEqual(engine.chat([{"role": "user", "content": "Hi"}]), "hello")
        self.assertEqual(engine.list_models(), ["fake:latest"])
        self.assertIsNone(engine.health())

    def test_engine_error_is_an_exception_for_safe_ui_messages(self):
        self.assertIsInstance(EngineError("offline"), Exception)


if __name__ == "__main__":
    unittest.main()
