import tempfile, unittest
from pathlib import Path
from unittest import mock
import app as app_module
from core import memory
class TestFactCommands(unittest.TestCase):
 def setUp(self):
  t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);p=mock.patch.object(memory,'MEMORY_FILE',str(Path(t.name)/'memory.json'));p.start();self.addCleanup(p.stop);self.c=app_module.app.test_client()
 def chat(self,s,on=True):return self.c.post('/chat',json={'message':s,'memory':on}).get_data(as_text=True)
 def test_add_list_remove_and_off(self):
  self.assertIn('Saved Python',self.chat('Remember that I know Python'))
  self.assertIn('Python',self.chat('What skills do I have?'))
  self.assertIn('already saved',self.chat('Remember that I know Python'))
  self.assertIn('not saved',self.chat('Remove cricket from my hobbies'))
  self.assertIn('Memory is off',self.chat('Remember that I know Flask',False))
