"""Fail when a function in src is too long or has another function inside it.

ruff has no rule for these two.
"""

import ast
import sys
from pathlib import Path

FUNCTION = (ast.FunctionDef, ast.AsyncFunctionDef)
MAX_LINES = 30


def check_function(function: ast.FunctionDef | ast.AsyncFunctionDef) -> list[str]:
    problems = []
    lines = function.end_lineno - function.lineno + 1
    if lines > MAX_LINES:
        problems.append(f"{function.name} has {lines} lines, the limit is {MAX_LINES}")
    for inner in ast.walk(function):
        if inner is not function and isinstance(inner, FUNCTION):
            problems.append(f"{function.name} has the function {inner.name} inside it")
    return problems


def main() -> None:
    failed = False
    for path in sorted(Path("src").rglob("*.py")):
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node, FUNCTION):
                for problem in check_function(node):
                    print(f"{path}:{node.lineno}: {problem}")
                    failed = True
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
