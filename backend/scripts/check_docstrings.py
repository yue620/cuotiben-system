"""检查 backend/app 下公共类与公共函数的 docstring 覆盖率。

公共定义指名字不以 ``_`` 开头的类和函数（含方法）。脚本只读不改代码，
发现缺失时逐条打印并以退出码 1 结束，便于 CI 或验收脚本直接调用。
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path

APP_DIR = Path(__file__).resolve().parents[1] / "app"


def public_definitions(tree: ast.AST) -> list[tuple[str, str, int]]:
    """返回 (类型, 限定名, 行号) 列表；匿名与下划线开头的定义不计入。"""
    found: list[tuple[str, str, int]] = []

    class Visitor(ast.NodeVisitor):
        def __init__(self) -> None:
            self.scope: list[str] = []

        def visit_ClassDef(self, node: ast.ClassDef) -> None:
            if not node.name.startswith("_"):
                found.append(("class", ".".join([*self.scope, node.name]), node.lineno))
            self.scope.append(node.name)
            self.generic_visit(node)
            self.scope.pop()

        def _visit_function(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
            if not node.name.startswith("_"):
                found.append(("def", ".".join([*self.scope, node.name]), node.lineno))
            self.scope.append(node.name)
            self.generic_visit(node)
            self.scope.pop()

        visit_FunctionDef = _visit_function
        visit_AsyncFunctionDef = _visit_function

    Visitor().visit(tree)
    return found


def main() -> int:
    """遍历 app 目录，打印缺失 docstring 的公共定义并返回退出码。"""
    missing: list[str] = []
    total = 0
    for path in sorted(APP_DIR.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for kind, name, lineno in public_definitions(tree):
            node = None
            for candidate in ast.walk(tree):
                if (
                    isinstance(candidate, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))
                    and candidate.name == name.split(".")[-1]
                    and candidate.lineno == lineno
                ):
                    node = candidate
                    break
            total += 1
            if node is None or ast.get_docstring(node) is None:
                missing.append(f"{path.relative_to(APP_DIR.parent)}:{lineno} {kind} {name}")

    if missing:
        print(
            f"公共定义 docstring 覆盖率 {(total - len(missing)) / total:.1%}，缺失 {len(missing)}/{total}："
        )
        for item in missing:
            print(f"  - {item}")
        return 1
    print(f"公共定义 docstring 覆盖率 100%（{total} 个）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
