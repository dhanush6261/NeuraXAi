import unittest
from unittest import mock

from core import config, llm


MESSAGES = [{"role": "system", "content": "You are NeuraXAi."}, {"role": "user", "content": "hello"}]


class FakeResponse:
    def __init__(self, status_code=200, lines=(), body=None, stream_error=None):
        self.status_code = status_code
        self.lines = lines
        self.body = body
        self.stream_error = stream_error
        self.close_calls = 0

    def iter_lines(self):
        yield from self.lines
        if self.stream_error is not None:
            raise self.stream_error

    def json(self):
        if isinstance(self.body, ValueError):
            raise self.body
        return self.body

    def close(self):
        self.close_calls += 1


class TestOllamaClient(unittest.TestCase):
    def setUp(self):
        patcher = mock.patch("core.llm.requests.post")
        self.post = patcher.start()
        self.addCleanup(patcher.stop)

    def test_connection_error_names_url(self):
        self.post.side_effect = llm.requests.ConnectionError("transport failure")
        with self.assertRaises(llm.OllamaError) as raised:
            next(llm.ask_llm_stream(MESSAGES))
        self.assertIn("Ollama is not reachable", str(raised.exception))

    def test_404_names_model_and_pull_command(self):
        response = FakeResponse(status_code=404)
        self.post.return_value = response
        with mock.patch.object(config, "MODEL", "example:mini"):
            with self.assertRaises(llm.OllamaError) as raised:
                next(llm.ask_llm_stream(MESSAGES))
        self.assertEqual(str(raised.exception), 'Model "example:mini" is not installed. Run: ollama pull example:mini')
        self.assertEqual(response.close_calls, 1)

    def test_invalid_chunks_report_protocol_error_and_close(self):
        invalid = (
            b"not json",
            b"\xff",  # the byte 0xFF: invalid UTF-8
            b"5",
            b"null",
            b'"text"',
            b"[]",
            b'{"message":{"content":3}}',
            b'{"message":{"content":null}}',
            b'{"message":"text"}',
        )
        for line in invalid:
            with self.subTest(line=line):
                response = FakeResponse(lines=[line])
                self.post.return_value = response
                with self.assertRaisesRegex(llm.OllamaError, "^Ollama sent an invalid streaming response\\.$"):
                    list(llm.ask_llm_stream(MESSAGES))
                self.assertEqual(response.close_calls, 1)

    def test_normal_stream_yields_message_content_and_closes(self):
        response = FakeResponse(lines=[
            b"",
            b'{"message":{"role":"assistant","content":"first"}}',
            b'{"message":{"role":"assistant","content":"second"}}',
            b'{"done":true}',
        ])
        self.post.return_value = response
        self.assertEqual(list(llm.ask_llm_stream(MESSAGES)), ["first", "second"])
        self.assertEqual(response.close_calls, 1)

    def test_request_uses_chat_endpoint_messages_and_timeouts(self):
        self.post.return_value = FakeResponse()
        with (mock.patch.object(config, "CONNECT_TIMEOUT", 1.5), mock.patch.object(config, "READ_TIMEOUT", 8.5)):
            list(llm.ask_llm_stream(MESSAGES))
        self.assertEqual(self.post.call_args.args[0], config.OLLAMA_URL + "/api/chat")
        self.assertEqual(self.post.call_args.kwargs["json"]["messages"], MESSAGES)
        self.assertNotIn("prompt", self.post.call_args.kwargs["json"])
        self.assertEqual(self.post.call_args.kwargs["timeout"], (1.5, 8.5))

    def test_requests_send_the_configured_context_window(self):
        self.post.return_value = FakeResponse()
        with mock.patch.object(config, "NUM_CTX", 2048):
            list(llm.ask_llm_stream(MESSAGES))
        self.assertEqual(self.post.call_args.kwargs["json"]["options"]["num_ctx"], 2048)

        self.post.return_value = FakeResponse(body={"message": {"content": "summary"}})
        with mock.patch.object(config, "NUM_CTX", 2048):
            self.assertEqual(llm.ask_llm(MESSAGES), "summary")
        self.assertEqual(self.post.call_args.kwargs["json"]["options"]["num_ctx"], 2048)

    def test_warns_when_the_real_prompt_exceeds_the_budget(self):
        done = b'{"done": true, "prompt_eval_count": %d}'
        with mock.patch.object(config, "CONTEXT_TOKENS", 1000):
            self.post.return_value = FakeResponse(lines=[b'{"message":{"content":"hi"}}', done % 1200])
            with self.assertLogs("engines.ollama_engine", level="WARNING") as logs:
                self.assertEqual(list(llm.ask_llm_stream(MESSAGES)), ["hi"])
            self.assertIn("Prompt used 1200 tokens", logs.output[0])

            self.post.return_value = FakeResponse(lines=[b'{"message":{"content":"hi"}}', done % 900])
            with self.assertNoLogs("engines.ollama_engine", level="WARNING"):
                list(llm.ask_llm_stream(MESSAGES))

    def test_closing_generator_early_closes_response(self):
        response = FakeResponse(lines=[
            b'{"message":{"role":"assistant","content":"first"}}',
            b'{"message":{"role":"assistant","content":"second"}}',
        ])
        self.post.return_value = response
        stream = llm.ask_llm_stream(MESSAGES)
        self.assertEqual(next(stream), "first")
        stream.close()
        self.assertEqual(response.close_calls, 1)


if __name__ == "__main__":
    unittest.main()
