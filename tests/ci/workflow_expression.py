"""Restricted evaluation of the reviewed Actions expression subset for tests."""
import ast
import re

def expression(text, context, success=True):
    """Evaluate this workflow's boolean/string subset, after actionlint validation."""
    text = text.strip().removeprefix("${{").removesuffix("}}").strip()
    text = text.replace("success()", repr(success)).replace("always()", "True").replace("failure()", repr(not success))
    text = re.sub(r"(?:github|steps|runner|matrix)\.[\w.-]+",
                  lambda match: repr(context[match.group()]), text)
    text = text.replace("&&", " and ").replace("||", " or ")
    tree = ast.parse(text, mode="eval")
    allowed = (ast.Expression, ast.Constant, ast.BoolOp, ast.And, ast.Or,
               ast.Compare, ast.Eq, ast.NotEq)
    if not all(isinstance(node, allowed) for node in ast.walk(tree)):
        raise ValueError("Unsupported workflow expression")
    return eval(compile(tree, "<workflow-expression>", "eval"), {"__builtins__": {}})

