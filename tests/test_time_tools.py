import unittest
from tools.datetime_tool import current_date, current_time
from tools.units import convert
class TestTimeTools(unittest.TestCase):
 def test_date_time_and_conversion(self):
  self.assertRegex(current_date(), r"^\d{4}-\d{2}-\d{2}$"); self.assertRegex(current_time("london"), r"^\d{2}:\d{2}$"); self.assertAlmostEqual(convert(10,"km","miles"),6.21371)
 def test_unknowns_are_clear(self):
  with self.assertRaisesRegex(ValueError,"don't know"): current_time("nowhere")
  with self.assertRaisesRegex(ValueError,"can't convert"): convert(1,"foo","bar")
