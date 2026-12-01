import unittest
from unittest import mock

from core import llm
from engines.base import EngineError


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


if __name__ == "__main__":
    unittest.main()
