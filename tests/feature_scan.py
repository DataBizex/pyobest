"""Code features used in level content, for the concept-order and inventory tests."""

from __future__ import annotations


def features(code: str) -> set[str]:
    import ast

    try:
        tree = ast.parse(code.replace("___", "x"))
    except SyntaxError:
        return set()
    found: set[str] = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Call):
            name = n.func.attr if isinstance(n.func, ast.Attribute) else getattr(n.func, "id", "")
            found.add(name)
        elif isinstance(n, ast.If):
            found.add("if")
        elif isinstance(n, ast.Compare):
            found.add("compare")
        elif isinstance(n, ast.For):
            found.add("for")
        elif isinstance(n, ast.While):
            found.add("while")
        elif isinstance(n, ast.List):
            found.add("list")
        elif isinstance(n, ast.Subscript):
            found.add("slice" if isinstance(n.slice, ast.Slice) else "index")
        elif isinstance(n, ast.JoinedStr):
            found.add("fstring")
        elif isinstance(n, ast.AugAssign):
            found.add("augassign")
        elif isinstance(n, ast.Assign) and any(isinstance(x, ast.Tuple) for x in n.targets):
            found.add("tuple_unpack")
        elif isinstance(n, ast.FunctionDef):
            found.add("def")
        elif isinstance(n, (ast.Import, ast.ImportFrom)):
            found.add("import")
        elif isinstance(n, ast.Constant) and isinstance(n.value, bool):
            found.add("bool")
        elif isinstance(n, ast.BoolOp):
            found.add("and" if isinstance(n.op, ast.And) else "or")
        elif isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.Not):
            found.add("not")
        elif isinstance(n, ast.Break):
            found.add("break")
        elif isinstance(n, ast.Continue):
            found.add("continue")
    return found
