import ast
import unittest

from ast_rule_pruner import RulePrunerError, prune_rules


class AstRulePrunerMatrixTests(unittest.TestCase):
    def test_rp_01_reachable_rule_retention(self) -> None:
        src = "def rule_pa_1071(x):\n    return x\n"
        result = prune_rules(src, {"rule_pa_1071"})
        self.assertEqual(result.pruned_ids, ())
        self.assertIn("rule_pa_1071", result.kept_ids)

    def test_rp_02_dead_branch_and_rule_pruning(self) -> None:
        src = (
            "def rule_active(x):\n    return x\n"
            "def rule_dead(x):\n    return 0\n"
            "if False:\n    x = 999\n"
        )
        result = prune_rules(src, {"rule_active"})
        self.assertIn("rule_dead", result.pruned_ids)
        self.assertIn("if_false_branch", result.pruned_ids)
        compiled = ast.parse(result.pruned_source)
        names = {n.name for n in compiled.body if isinstance(n, ast.FunctionDef)}
        self.assertEqual(names, {"rule_active"})

    def test_rp_03_dynamic_ref_retained_fail_closed(self) -> None:
        src = "def rule_dynamic(obj, name):\n    return getattr(obj, name)\n"
        result = prune_rules(src, set())
        self.assertEqual(result.pruned_ids, ())
        self.assertEqual(result.retained_dynamic_ids, ("rule_dynamic",))
        self.assertIn("UNPRUNABLE_DYNAMIC_REF:rule_dynamic", result.warnings)

    def test_rp_04_semantic_equivalence_on_pruned_ast(self) -> None:
        src = (
            "def rule_keep(v):\n    return v + 5\n"
            "def rule_drop(v):\n    return v - 5\n"
        )
        orig_ns: dict = {}
        exec(compile(ast.parse(src), "<orig>", "exec"), orig_ns)

        pruned = prune_rules(src, {"rule_keep"})
        pruned_ns: dict = {}
        exec(compile(ast.parse(pruned.pruned_source), "<pruned>", "exec"), pruned_ns)
        self.assertEqual(orig_ns["rule_keep"](10), pruned_ns["rule_keep"](10))

    def test_rp_05_non_stdlib_import_rejected(self) -> None:
        src = "import requests\ndef rule_x():\n    return 1\n"
        with self.assertRaises(RulePrunerError):
            prune_rules(src, {"rule_x"})


if __name__ == "__main__":
    unittest.main()
