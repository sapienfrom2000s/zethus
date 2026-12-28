"""Fail when a function in src has another function inside it. ruff has no rule for this."""

import ast
import sys
from pathlib import Path

FUNCTION = (ast.FunctionDef, ast.AsyncFunctionDef)


def main() -> None:
    found = False
    for path in sorted(Path("src").rglob("*.py")):
        for outer in ast.walk(ast.parse(path.read_text())):
            if not isinstance(outer, FUNCTION):
                continue
            for inner in ast.walk(outer):
                if inner is not outer and isinstance(inner, FUNCTION):
                    print(f"{path}:{inner.lineno}: {inner.name} is inside {outer.name}")
                    found = True
    if found:
        sys.exit(1)


if __name__ == "__main__":
    main()
