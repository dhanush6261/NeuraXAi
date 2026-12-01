import unittest
from eval.checks import evaluate
class TestEvalChecks(unittest.TestCase):
 def test_bullets_and_lines(self): self.assertTrue(all(x["passed"] for x in evaluate("- one\n- two",[{"kind":"min_bullets","value":2},{"kind":"max_bullets","value":2}])))
 def test_telugu_and_contains(self): self.assertTrue(all(x["passed"] for x in evaluate("తెలుగు AI",[{"kind":"telugu","value":True},{"kind":"contains","value":"AI"}])))
 def test_unknown_kind(self):
  with self.assertRaises(ValueError): evaluate("x",[{"kind":"bad","value":1}])
