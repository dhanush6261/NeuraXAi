import unittest
from unittest import mock
from core import config
from core.router import proposed_tool_call

class TestModelToolCalls(unittest.TestCase):
 def test_malformed_unknown_and_invalid_fall_back(self):
  import app
  for raw in ("junk", '{"tool":"missing","arguments":{}}', '{"tool":"calculator","arguments":"bad"}'):
   self.assertIsNone(proposed_tool_call(raw,app._TOOLS))
 def test_valid_proposal_executes_through_tool_executor(self):
  import app
  with mock.patch.object(config,"MODEL_TOOL_CALLS_ENABLED",True), mock.patch.object(app,"ask_llm",return_value='{"tool":"calculator","arguments":{"expression":"2+2"}}'), mock.patch.object(app,"ask_llm_stream") as stream:
   stream.return_value=iter(["four"])
   response=app.app.test_client().post("/chat",json={"message":"please solve this","memory":False})
  self.assertEqual(response.status_code,200); self.assertEqual(response.get_data(as_text=True),"four")
