"""A deliberately small arithmetic evaluator; it never uses ``eval``."""

import ast
import math
import operator
import re


class CalculatorError(ValueError):
    pass


_BINARY = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}
_MAX_ABS_VALUE = 10**12
_MAX_EXPONENT = 12


def evaluate(expression):
    """Evaluate safe arithmetic and return an ``int`` when it is exact."""
    if not isinstance(expression, str) or not expression.strip():
        raise CalculatorError("expression must not be empty")
    normalized = _normalize(expression)
    try:
        tree = ast.parse(normalized, mode="eval")
    except SyntaxError as error:
        raise CalculatorError("invalid arithmetic expression") from error
    value = _evaluate(tree.body)
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value


def _normalize(expression):
    text = expression.strip().lower()
    text = re.sub(r"\bof\b", "*", text)
    # A percentage is a number directly followed by %, unlike modulo where a
    # second operand follows (for example, ``5 % 2``).
    text = re.sub(r"(\d+(?:\.\d+)?)%(?=\s*(?:\*|\)|$))", r"(\1/100)", text)
    return text


def _evaluate(node):
    if isinstance(node, ast.Constant) and type(node.value) in {int, float}:
        return _bounded(node.value)
    if isinstance(node, ast.UnaryOp) and type(node.op) in {ast.UAdd, ast.USub}:
        value = _evaluate(node.operand)
        return _bounded(value if isinstance(node.op, ast.UAdd) else -value)
    if isinstance(node, ast.BinOp) and type(node.op) in _BINARY:
        left, right = _evaluate(node.left), _evaluate(node.right)
        if isinstance(node.op, ast.Pow) and abs(right) > _MAX_EXPONENT:
            raise CalculatorError("exponent is too large")
        try:
            return _bounded(_BINARY[type(node.op)](left, right))
        except ZeroDivisionError as error:
            raise CalculatorError("division by zero is not allowed") from error
        except (OverflowError, ValueError) as error:
            raise CalculatorError("result is outside the supported range") from error
    raise CalculatorError("only numbers and + - * / ** % parentheses are allowed")


def _bounded(value):
    if not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value):
        raise CalculatorError("result is outside the supported range")
    if abs(value) > _MAX_ABS_VALUE:
        raise CalculatorError("result is outside the supported range")
    return value
