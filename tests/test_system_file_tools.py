import tempfile
import unittest
from pathlib import Path
from safety.paths import UnsafePath
from tools.files import list_files
from tools.text_tools import count_text
from tools.system_info import describe_system
from core.router import route
class TestSystemFileTools(unittest.TestCase):
 def test_listing_is_capped_and_rejects_escape(self):
  with tempfile.TemporaryDirectory() as folder, tempfile.TemporaryDirectory() as outside:
   root=Path(folder); [ (root/f"{n}.txt").write_text("x") for n in range(3) ]
   self.assertEqual(len(list_files(root,[root],limit=2)["entries"]),2); self.assertTrue(list_files(root,[root],limit=2)["more"])
   with self.assertRaises(UnsafePath): list_files(Path(outside),[root])
 def test_counts_text(self): self.assertEqual(count_text("one two\nthree"),{"words":3,"lines":2})
 def test_system_summary_has_ram(self): self.assertIn("RAM:", describe_system())
 def test_router_maps_safe_tools(self):
  self.assertEqual(route("Show my laptop RAM"),("system_info",{})); self.assertEqual(route("Show files in approved folder"),("list_files",{})); self.assertEqual(route("Count words in one two"),("count_text",{"text":"one two"}))
