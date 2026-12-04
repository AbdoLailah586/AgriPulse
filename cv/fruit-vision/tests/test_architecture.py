"""Enforces the modular-monolith boundaries: a module may import only what is listed."""
import ast
from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[1] / "src" / "fruitvision"
ALLOWED = {
    "core": set(),
    "preprocessing": {"core"},
    "models": {"core"},
    "alerts": set(),
    "camera": {"core", "preprocessing"},
    "data": {"core", "preprocessing"},
    "inference": {"core", "preprocessing"},
    "training": {"core", "preprocessing", "data", "models"},
    "evaluation": {"core", "preprocessing", "data", "training"},
    "export": {"core", "training"},
    "benchmarking": {"core", "inference", "training"},
}


def imports(path: Path) -> set[str]:
    package = ("fruitvision",) + path.relative_to(PACKAGE).parts[:-1]
    found = set()
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.ImportFrom) and node.level:
            base = package[: len(package) - node.level + 1]
            found.add(".".join(base + tuple((node.module or "").split("."))))
        elif isinstance(node, ast.ImportFrom):
            found.add(node.module)
        elif isinstance(node, ast.Import):
            found.update(a.name for a in node.names)
    return found


def test_module_boundaries():
    for module, allowed in ALLOWED.items():
        for path in (PACKAGE / module).rglob("*.py"):
            used = {name.split(".")[1] for name in imports(path) if name.startswith("fruitvision.")}
            assert used - {module} <= allowed, f"{path.name} in {module} imports {used - allowed - {module}}"


def test_edge_modules_do_not_need_torch():
    for module in ("core", "preprocessing", "inference", "camera", "alerts"):
        for path in (PACKAGE / module).rglob("*.py"):
            assert not any(n.split(".")[0] in ("torch", "torchvision") for n in imports(path)), path
