"""#10: AST stdlib-purity gate for wildcards/ modules."""
import ast
import sys
from pathlib import Path

STDLIB = set(getattr(sys, "stdlib_module_names", ()))
LOCAL_MODS = {p.stem for p in Path(__file__).parent.glob("*.py")}

def check_purity(target_dir: Path) -> list:
    violations = []
    for path in sorted(target_dir.glob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    top = alias.name.split(".")[0]
                    if top not in STDLIB and top not in LOCAL_MODS:
                        violations.append(f"{path.name}: forbidden import {top}")
            elif isinstance(node, ast.ImportFrom) and node.module:
                top = node.module.split(".")[0]
                if top not in STDLIB and top not in LOCAL_MODS:
                    violations.append(f"{path.name}: forbidden from-import {top}")
    return violations
