import unittest
from unittest import mock
from engines.base import EngineError
from engines.ollama_engine import OllamaEngine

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
