import unittest

from tools.calculator import CalculatorError, evaluate


class TestCalculator(unittest.TestCase):
    def test_operators_parentheses_and_percentages(self):
        self.assertEqual(evaluate("25% of 15000"), 3750)
        self.assertEqual(evaluate("(2 + 3) * 4 - 6 / 2"), 17)
        self.assertEqual(evaluate("2 ** 3 % 3"), 2)

    def test_rejects_python_and_unsafe_math(self):
        for expression in ("__import__('os')", "x + 1", "(1).__class__", "9**9**9", "1 / 0"):
            with self.subTest(expression=expression):
                with self.assertRaises(CalculatorError):
                    evaluate(expression)


if __name__ == "__main__":
    unittest.main()
