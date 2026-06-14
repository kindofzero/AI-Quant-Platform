"""Conservative workspace inventory and cleanup utility.

Usage examples:
    python tools/workspace_maintenance.py --dry-run
    python tools/workspace_maintenance.py --apply
    python tools/workspace_maintenance.py --write-inventory
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from workspace_structure import (
    DISPOSABLE_DIR_NAMES,
    DISPOSABLE_FILE_SUFFIXES,
    ENV_OR_VENDOR_DIR_NAMES,
    EXPLICIT_TEMP_FILES,
    PROTECTED_DIR_NAMES,
    area_table,
)


@dataclass(frozen=True)
class CleanupCandidate:
    path: Path
    kind: str
    reason: str
    bytes_estimate: int


def _is_relative_to(path: Path, parent: Path) -> bool:
    try:
        path.relative_to(parent)
        return True
    except ValueError:
        return False


def _has_part(path: Path, names: frozenset[str]) -> bool:
    return any(part in names for part in path.parts)


def _is_ignored(path: Path) -> bool:
    rel = path.relative_to(ROOT)
    return _has_part(rel, ENV_OR_VENDOR_DIR_NAMES)


def _is_protected(path: Path) -> bool:
    rel = path.relative_to(ROOT)
    return _has_part(rel, PROTECTED_DIR_NAMES)


def _estimate_size(path: Path) -> int:
    if path.is_file():
        try:
            return path.stat().st_size
        except OSError:
            return 0
    total = 0
    for child in path.rglob("*"):
        if child.is_file():
            try:
                total += child.stat().st_size
            except OSError:
                pass
    return total


def iter_cleanup_candidates() -> list[CleanupCandidate]:
    candidates: list[CleanupCandidate] = []
    disposable_dirs: list[Path] = []

    for path in ROOT.rglob("*"):
        try:
            resolved = path.resolve()
        except OSError:
            continue
        if not _is_relative_to(resolved, ROOT):
            continue
        if _is_ignored(resolved):
            continue

        if path.is_dir() and path.name in DISPOSABLE_DIR_NAMES and not _is_protected(resolved):
            disposable_dirs.append(resolved)
            candidates.append(
                CleanupCandidate(
                    path=resolved,
                    kind="directory",
                    reason="Python bytecode cache",
                    bytes_estimate=_estimate_size(resolved),
                )
            )
            continue

        if path.is_file() and path.suffix.lower() in DISPOSABLE_FILE_SUFFIXES and not _is_protected(resolved):
            if any(_is_relative_to(resolved, cache_dir) for cache_dir in disposable_dirs):
                continue
            candidates.append(
                CleanupCandidate(
                    path=resolved,
                    kind="file",
                    reason="Python bytecode file",
                    bytes_estimate=_estimate_size(resolved),
                )
            )

    for rel in EXPLICIT_TEMP_FILES:
        path = (ROOT / rel).resolve()
        if path.exists() and _is_relative_to(path, ROOT) and not _is_ignored(path):
            candidates.append(
                CleanupCandidate(
                    path=path,
                    kind="file" if path.is_file() else "directory",
                    reason="Explicit temporary audit artifact",
                    bytes_estimate=_estimate_size(path),
                )
            )

    unique: dict[Path, CleanupCandidate] = {}
    for candidate in candidates:
        unique[candidate.path] = candidate
    return sorted(unique.values(), key=lambda item: str(item.path).lower())


def workspace_inventory() -> dict[str, object]:
    roots = []
    for child in sorted(ROOT.iterdir(), key=lambda p: p.name.lower()):
        if not child.is_dir() or child.name in ENV_OR_VENDOR_DIR_NAMES:
            continue
        files = 0
        bytes_total = 0
        for file_path in child.rglob("*"):
            if file_path.is_file():
                files += 1
                try:
                    bytes_total += file_path.stat().st_size
                except OSError:
                    pass
        roots.append(
            {
                "name": child.name,
                "files": files,
                "mb": round(bytes_total / (1024 * 1024), 3),
                "protected": child.name in PROTECTED_DIR_NAMES,
            }
        )

    candidates = iter_cleanup_candidates()
    return {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "root": str(ROOT),
        "layout_policy": area_table(),
        "root_directories": roots,
        "safe_cleanup": {
            "count": len(candidates),
            "mb": round(sum(c.bytes_estimate for c in candidates) / (1024 * 1024), 3),
            "items": [
                {
                    "path": str(c.path.relative_to(ROOT)),
                    "kind": c.kind,
                    "reason": c.reason,
                    "bytes": c.bytes_estimate,
                }
                for c in candidates
            ],
        },
    }


def write_inventory() -> Path:
    output = ROOT / ".runtime" / "workspace_inventory_latest.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(workspace_inventory(), indent=2), encoding="utf-8")
    return output


def apply_cleanup(candidates: list[CleanupCandidate]) -> list[str]:
    removed: list[str] = []
    for candidate in candidates:
        path = candidate.path.resolve()
        if not _is_relative_to(path, ROOT):
            raise RuntimeError(f"Refusing to clean outside workspace: {path}")
        if _is_ignored(path):
            raise RuntimeError(f"Refusing to clean ignored/vendor path: {path}")
        if _is_protected(path) and path.relative_to(ROOT) not in EXPLICIT_TEMP_FILES:
            raise RuntimeError(f"Refusing to clean protected path: {path}")

        if path.is_dir():
            if path.is_symlink():
                raise RuntimeError(f"Refusing to remove symlink directory: {path}")
            shutil.rmtree(path)
            removed.append(str(path.relative_to(ROOT)))
        elif path.is_file():
            path.unlink()
            removed.append(str(path.relative_to(ROOT)))
    return removed


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="Print safe cleanup candidates.")
    parser.add_argument("--apply", action="store_true", help="Apply safe cleanup candidates.")
    parser.add_argument("--write-inventory", action="store_true", help="Write .runtime/workspace_inventory_latest.json.")
    args = parser.parse_args()

    if not (args.dry_run or args.apply or args.write_inventory):
        args.dry_run = True

    candidates = iter_cleanup_candidates()
    if args.dry_run:
        print(f"Safe cleanup candidates: {len(candidates)}")
        print(f"Estimated size: {sum(c.bytes_estimate for c in candidates) / (1024 * 1024):.3f} MB")
        for candidate in candidates[:200]:
            rel = candidate.path.relative_to(ROOT)
            print(f"- {candidate.kind}: {rel} ({candidate.reason}, {candidate.bytes_estimate} bytes)")
        if len(candidates) > 200:
            print(f"... {len(candidates) - 200} more")

    if args.apply:
        removed = apply_cleanup(candidates)
        print(f"Removed {len(removed)} safe cleanup item(s).")
        for rel in removed[:200]:
            print(f"- {rel}")
        if len(removed) > 200:
            print(f"... {len(removed) - 200} more")

    if args.write_inventory:
        output = write_inventory()
        print(f"Wrote inventory: {output}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
