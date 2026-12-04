import unittest
from unittest import mock
from core.router import route
class TestRouter(unittest.TestCase):
 def test_english_and_telugu_routes(self):
  self.assertEqual(route("What time is it in London?"),("time",{"city":"london"})); self.assertEqual(route("Convert 10 km to miles"),("convert",{"value":10.0,"source":"km","target":"miles"})); self.assertEqual(route("ఈరోజు తేదీ ఏమిటి"),("date",{}))
 def test_unknown_input_is_not_routed(self): self.assertIsNone(route("tell me a joke"))
 def test_route_skips_model(self):
  import app
  with mock.patch.object(app,"ask_llm_stream") as model:
   response=app.app.test_client().post("/chat",json={"message":"Convert 10 km to miles","memory":False})
  self.assertEqual(response.status_code,200); self.assertIn("6.21371",response.get_data(as_text=True)); model.assert_not_called()
