"""AST-based dead-rule pruner (stdlib-only, fail-closed on dynamic refs).

Purpose:
  Remove unreachable/dead rule defs from rule source while preserving semantics
  for active rules. Never executes untrusted rule code.

Fail-closed:
  - rejects non-stdlib imports
  - refuses to prune dynamic-ref constructs (getattr/eval/exec/vars/locals/globals)
  - syntax errors raise RulePrunerError
"""

from __future__ import annotations

import ast
import sys
from dataclasses import dataclass

DYNAMIC_CALL_NAMES: frozenset[str] = frozenset({"getattr", "eval", "exec", "vars", "locals", "globals"})


class RulePrunerError(ValueError):
    """Raised when rule AST fails syntax, import-purity, or structural checks."""


@dataclass(frozen=True)
class PruneResult:
    pruned_source: str
    kept_ids: tuple[str, ...]
    pruned_ids: tuple[str, ...]
    retained_dynamic_ids: tuple[str, ...]
    warnings: tuple[str, ...]


def _validate_stdlib_imports(tree: ast.Module) -> None:
    stdlib_names = sys.stdlib_module_names
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                root = alias.name.split(".", 1)[0]
                if root not in stdlib_names:
                    raise RulePrunerError(f"Non-stdlib import rejected: {alias.name}")
        elif isinstance(node, ast.ImportFrom) and node.module:
            root = node.module.split(".", 1)[0]
            if root not in stdlib_names:
                raise RulePrunerError(f"Non-stdlib import rejected: {node.module}")


def _contains_dynamic_ref(node: ast.AST) -> bool:
    for child in ast.walk(node):
        if isinstance(child, ast.Call):
            if isinstance(child.func, ast.Name) and child.func.id in DYNAMIC_CALL_NAMES:
                return True
    return False


def _rule_id_for_stmt(stmt: ast.stmt) -> str | None:
    if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        return stmt.name
    if isinstance(stmt, ast.Assign) and len(stmt.targets) == 1 and isinstance(stmt.targets[0], ast.Name):
        return stmt.targets[0].id
    return None


def _is_constant_false(test: ast.expr) -> bool:
    return isinstance(test, ast.Constant) and test.value is False


class _RuleTransformer(ast.NodeTransformer):
    def __init__(self, active_rule_ids: set[str]) -> None:
        self.active_rule_ids = active_rule_ids
        self.kept_ids: list[str] = []
        self.pruned_ids: list[str] = []
        self.retained_dynamic_ids: list[str] = []
        self.warnings: list[str] = []

    def visit_If(self, node: ast.If) -> ast.AST | list[ast.stmt]:
        if _is_constant_false(node.test):
            self.pruned_ids.append("if_false_branch")
            return []
        self.generic_visit(node)
        return node

    def visit_FunctionDef(self, node: ast.FunctionDef) -> ast.AST | list[ast.stmt]:
        return self._handle_named_rule(node)

    def visit_ClassDef(self, node: ast.ClassDef) -> ast.AST | list[ast.stmt]:
        return self._handle_named_rule(node)

    def visit_Assign(self, node: ast.Assign) -> ast.AST | list[ast.stmt]:
        rule_id = _rule_id_for_stmt(node)
        if rule_id is None or not rule_id.startswith("RULE_"):
            return node
        return self._handle_named_rule(node, explicit_id=rule_id)

    def _handle_named_rule(
        self,
        node: ast.stmt,
        explicit_id: str | None = None,
    ) -> ast.AST | list[ast.stmt]:
        rule_id = explicit_id or _rule_id_for_stmt(node) or "<anon>"
        if _contains_dynamic_ref(node):
            self.retained_dynamic_ids.append(rule_id)
            self.warnings.append(f"UNPRUNABLE_DYNAMIC_REF:{rule_id}")
            self.kept_ids.append(rule_id)
            return node

        if rule_id in self.active_rule_ids or not rule_id.startswith(("rule_", "RULE_")):
            self.kept_ids.append(rule_id)
            return node

        self.pruned_ids.append(rule_id)
        return []


def prune_rules(source_text: str, active_rule_ids: set[str] | list[str] | tuple[str, ...]) -> PruneResult:
    try:
        tree = ast.parse(source_text)
    except SyntaxError as exc:
        raise RulePrunerError(f"Invalid rule AST: {exc}") from exc

    _validate_stdlib_imports(tree)
    transformer = _RuleTransformer(set(active_rule_ids))
    transformed = transformer.visit(tree)
    ast.fix_missing_locations(transformed)
    pruned_source = ast.unparse(transformed) + "\n"

    return PruneResult(
        pruned_source=pruned_source,
        kept_ids=tuple(transformer.kept_ids),
        pruned_ids=tuple(transformer.pruned_ids),
        retained_dynamic_ids=tuple(transformer.retained_dynamic_ids),
        warnings=tuple(transformer.warnings),
    )
