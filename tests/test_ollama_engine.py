import unittest
from unittest import mock
from core import config
from engines.base import EngineError
from engines.ollama_engine import HEALTH_TIMEOUT, OllamaEngine

class Response:
    def __init__(self, status=200, body=None, lines=()): self.status_code,self.body,self.lines,self.closed=status,body,lines,False
    def json(self): return self.body
    def iter_lines(self): yield from self.lines
    def close(self): self.closed=True

class TestOllamaEngine(unittest.TestCase):
    def setUp(self):
        self.post=mock.patch("engines.ollama_engine.requests.post").start(); self.get=mock.patch("engines.ollama_engine.requests.get").start(); self.addCleanup(mock.patch.stopall)
    def test_streams_and_closes(self):
        response=Response(lines=[b'{"message":{"content":"Hello"}}',b'{"done":true}']); self.post.return_value=response
        self.assertEqual(list(OllamaEngine().chat_stream([{"role":"user","content":"Hi"}])),["Hello"]); self.assertTrue(response.closed)
    def test_non_streaming_format(self):
        self.post.return_value=Response(body={"message":{"content":"{}"}}); schema={"type":"object"}
        self.assertEqual(OllamaEngine().chat([],response_format=schema),"{}"); self.assertEqual(self.post.call_args.kwargs["json"]["format"],schema)
    def test_models_and_health(self):
        self.get.return_value=Response(body={"models":[{"name":"phi3:mini"}]}); engine=OllamaEngine()
        self.assertEqual(engine.list_models(),["phi3:mini"]); self.assertIsNone(engine.health())
    def test_missing_model_has_pull_hint(self):
        self.post.return_value=Response(status=404)
        with self.assertRaisesRegex(EngineError,"ollama pull"): list(OllamaEngine(model="missing:tag").chat_stream([]))
    def test_health_is_quick_and_checks_the_configured_model(self):
        self.get.return_value=Response(body={"models":[{"name":"phi3:latest"},{"name":"qwen3.5:4b"}]})
        OllamaEngine(model="phi3").health()  # untagged names are listed as ":latest"
        OllamaEngine(model="qwen3.5:4b").health()
        self.assertEqual(self.get.call_args.kwargs["timeout"], (config.CONNECT_TIMEOUT, HEALTH_TIMEOUT))
        with self.assertRaisesRegex(EngineError, r'Model "llama3:8b" is not installed\. Run: ollama pull llama3:8b'):
            OllamaEngine(model="llama3:8b").health()
    def test_prompt_warning_explains_what_it_means(self):
        self.post.return_value=Response(lines=[b'{"message":{"content":"hi"}}',b'{"done":true,"prompt_eval_count":99999}'])
        with self.assertLogs("engines.ollama_engine", level="WARNING") as logs:
            list(OllamaEngine().chat_stream([]))
        self.assertIn("Prompt used 99999 tokens", logs.output[0])
        self.assertIn("Ollama may have cut the history", logs.output[0])
