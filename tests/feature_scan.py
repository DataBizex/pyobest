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
            for kw in n.keywords:
                if kw.arg == "key":
                    found.add("key_arg")
                elif kw.arg:
                    found.add("keyword_arg")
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
            if n.name.startswith("test_"):
                found.add("test_function")
            if n.args.defaults or n.args.kw_defaults:
                found.add("default_arg")
            body = n.body
            if (
                body
                and isinstance(body[0], ast.Expr)
                and isinstance(body[0].value, ast.Constant)
                and isinstance(body[0].value.value, str)
            ):
                found.add("docstring")
        elif isinstance(n, ast.Return):
            found.add("return")
        elif isinstance(n, ast.Global):
            found.add("global")
        elif isinstance(n, ast.Lambda):
            found.add("lambda")
        elif isinstance(n, (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):
            found.add("comprehension")
            if any(g.ifs for g in n.generators):
                found.add("comprehension_if")
        elif isinstance(n, ast.Import):
            found.add("import")
        elif isinstance(n, ast.ImportFrom):
            found.add("from_import")
        elif isinstance(n, ast.Try):
            found.add("try")
        elif isinstance(n, ast.Raise):
            found.add("raise")
        elif isinstance(n, ast.With):
            found.add("with")
        elif isinstance(n, ast.Assert):
            found.add("assert")
        elif isinstance(n, ast.ClassDef):
            found.add("class")
            if n.bases:
                found.add("inherit")
            for item in n.body:
                if not isinstance(item, ast.FunctionDef):
                    continue
                found.add("method")
                if item.name == "__init__":
                    found.add("init")
                elif item.name == "__str__":
                    found.add("dunder_str")
                elif item.name in ("__repr__", "__eq__", "__len__"):
                    found.add("dunder_special")
                if any(isinstance(d, ast.Name) and d.id == "property" for d in item.decorator_list):
                    found.add("property")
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
