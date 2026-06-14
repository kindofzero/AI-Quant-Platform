"""Audit local Python source dependencies without touching runtime artifacts.

The goal is not to enforce a perfect architecture. It gives refactor passes a
quick view of local imports, parse failures, and obvious cycles before moving
code between modules.
"""

from __future__ import annotations

import argparse
import ast
import json
import sys
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


SKIP_DIR_PARTS = {
    ".git",
    ".hg",
    ".svn",
    ".wsl_mamba2_env",
    ".venv",
    "venv",
    "env",
    "__pycache__",
    "_restore_points",
    "catboost_info",
    "cache",
    "docx_render_top10",
    "external_model_envs",
    "external_models",
    "logs",
    "node_modules",
    "notebooks",
    "outputs",
    "tmp",
}

SKIP_RUNTIME_SUBDIRS = {
    "manual_backups",
    "jobs",
    "training_recovery",
    "mamba2_smoke_test",
}


@dataclass(frozen=True)
class SourceModule:
    module: str
    path: Path


def _module_name(path: Path) -> str:
    rel = path.relative_to(ROOT).with_suffix("")
    parts = list(rel.parts)
    if parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts)


def _should_skip(path: Path) -> bool:
    rel_parts = path.relative_to(ROOT).parts
    if any(part in SKIP_DIR_PARTS for part in rel_parts):
        return True
    if rel_parts and rel_parts[0] == ".runtime" and any(part in SKIP_RUNTIME_SUBDIRS for part in rel_parts[1:]):
        return True
    return False


def _iter_source_modules() -> list[SourceModule]:
    modules: list[SourceModule] = []
    for path in ROOT.rglob("*.py"):
        if _should_skip(path):
            continue
        modules.append(SourceModule(module=_module_name(path), path=path))
    return sorted(modules, key=lambda item: item.module)


def _relative_import_base(current_module: str, level: int) -> str:
    parts = current_module.split(".")
    if len(parts) == 1:
        return ""
    base_parts = parts[:-1]
    if level > 1:
        base_parts = base_parts[: max(0, len(base_parts) - (level - 1))]
    return ".".join(base_parts)


def _resolve_local_import(import_name: str, local_modules: set[str], top_packages: set[str]) -> str | None:
    if not import_name:
        return None
    candidates = [import_name]
    parts = import_name.split(".")
    while len(parts) > 1:
        parts.pop()
        candidates.append(".".join(parts))
    for candidate in candidates:
        if candidate in local_modules:
            return candidate
    top = import_name.split(".", 1)[0]
    if top in top_packages:
        return top
    return None


def _module_imports(source: str, module: str, local_modules: set[str], top_packages: set[str]) -> set[str]:
    tree = ast.parse(source)
    imports: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                resolved = _resolve_local_import(alias.name, local_modules, top_packages)
                if resolved and resolved != module:
                    imports.add(resolved)
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                base = _relative_import_base(module, node.level)
                name = f"{base}.{node.module}".strip(".") if node.module else base
            else:
                name = node.module or ""
            resolved = _resolve_local_import(name, local_modules, top_packages)
            if resolved and resolved != module:
                imports.add(resolved)
    return imports


def _find_cycles(graph: dict[str, set[str]], limit: int = 50) -> list[list[str]]:
    cycles: list[list[str]] = []
    visiting: set[str] = set()
    visited: set[str] = set()
    stack: list[str] = []

    def visit(node: str) -> None:
        if len(cycles) >= limit:
            return
        if node in visiting:
            start = stack.index(node) if node in stack else 0
            cycle = stack[start:] + [node]
            normalized = cycle[:-1]
            if normalized:
                smallest = min(range(len(normalized)), key=lambda index: normalized[index])
                rotated = normalized[smallest:] + normalized[:smallest]
                rotated.append(rotated[0])
                if rotated not in cycles:
                    cycles.append(rotated)
            return
        if node in visited:
            return
        visiting.add(node)
        stack.append(node)
        for dependency in sorted(graph.get(node, ())):
            if dependency in graph:
                visit(dependency)
        stack.pop()
        visiting.remove(node)
        visited.add(node)

    for module in sorted(graph):
        visit(module)
    return cycles


def build_audit() -> dict[str, object]:
    modules = _iter_source_modules()
    local_modules = {item.module for item in modules}
    top_packages = {module.split(".", 1)[0] for module in local_modules}
    graph: dict[str, set[str]] = {}
    parse_errors: list[dict[str, str]] = []

    for item in modules:
        try:
            source = item.path.read_text(encoding="utf-8")
            graph[item.module] = _module_imports(source, item.module, local_modules, top_packages)
        except Exception as exc:
            graph[item.module] = set()
            parse_errors.append(
                {
                    "module": item.module,
                    "path": str(item.path.relative_to(ROOT)),
                    "error": f"{type(exc).__name__}: {exc}",
                }
            )

    reverse: dict[str, set[str]] = defaultdict(set)
    for module, dependencies in graph.items():
        for dependency in dependencies:
            reverse[dependency].add(module)

    module_rows = [
        {
            "module": module,
            "path": str(next(item.path.relative_to(ROOT) for item in modules if item.module == module)),
            "local_imports": sorted(graph[module]),
            "imported_by_count": len(reverse.get(module, set())),
        }
        for module in sorted(graph)
    ]
    cycles = _find_cycles(graph)
    hotspots = sorted(
        (
            {
                "module": module,
                "imports": len(dependencies),
                "imported_by": len(reverse.get(module, set())),
            }
            for module, dependencies in graph.items()
        ),
        key=lambda row: (int(row["imported_by"]), int(row["imports"]), str(row["module"])),
        reverse=True,
    )[:25]

    return {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "root": str(ROOT),
        "module_count": len(modules),
        "local_edge_count": sum(len(dependencies) for dependencies in graph.values()),
        "parse_errors": parse_errors,
        "cycle_count_limited": len(cycles),
        "cycles": cycles,
        "hotspots": hotspots,
        "modules": module_rows,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default=str(ROOT / ".runtime" / "audits" / "source_dependency_audit_latest.json"))
    args = parser.parse_args()

    audit = build_audit()
    output = Path(args.output)
    if not output.is_absolute():
        output = ROOT / output
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(audit, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Source modules: {audit['module_count']}")
    print(f"Local import edges: {audit['local_edge_count']}")
    print(f"Parse errors: {len(audit['parse_errors'])}")
    print(f"Cycles (limited): {audit['cycle_count_limited']}")
    print(f"Wrote audit: {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
