#!/usr/bin/env python3
"""Read-only restore receipt checker for a declared synthetic workspace."""

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path, PurePosixPath
import unicodedata

PORTABLE_COMPONENT = re.compile(r'^[^<>:"/\\|?*\x00-\x1f\x7f]{1,160}$')
WINDOWS_RESERVED = (
    {"CON", "PRN", "AUX", "NUL"}
    | {f"COM{number}" for number in range(1, 10)}
    | {f"LPT{number}" for number in range(1, 10)}
)


class DuplicateKey(ValueError):
    pass


def _pairs(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise DuplicateKey("duplicate JSON key")
        out[key] = value
    return out


def load_json(path):
    with path.open("r", encoding="utf-8") as handle:
        return json.load(
            handle,
            object_pairs_hook=_pairs,
            parse_constant=lambda _: (_ for _ in ()).throw(
                ValueError("non-finite number")
            ),
        )


def relpath(value):
    if not isinstance(value, str) or not value or value.startswith(("/", "./", "\\")):
        raise ValueError("invalid relative path")
    if (
        value in (".", "..")
        or "//" in value
        or "/./" in value
        or value.endswith(("/", "/."))
    ):
        raise ValueError("invalid relative path")
    p = PurePosixPath(value)
    if (
        p.is_absolute()
        or ".." in p.parts
        or any(not portable_component(x) for x in p.parts)
    ):
        raise ValueError("invalid relative path")
    return p


def portable_component(value):
    if (
        not PORTABLE_COMPONENT.fullmatch(value)
        or any(unicodedata.category(ch) in ("Cc", "Cs") for ch in value)
        or value != value.strip()
        or value.endswith((".", " "))
        or value.split(".", 1)[0].rstrip().upper() in WINDOWS_RESERVED
    ):
        return False
    return True


def safe_file(root, value):
    p = root / relpath(value)
    current = root
    for part in p.relative_to(root).parts:
        current = current / part
        if current.is_symlink():
            raise ValueError("symlink is not allowed")
    if not p.exists() or not p.is_file():
        return None
    return p


def declared_path(root, value):
    rel = relpath(value)
    current = root
    for part in rel.parts:
        current = current / part
        if current.is_symlink():
            raise ValueError("symlink is not allowed")
    return current


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def check(input_path):
    spec = load_json(input_path)
    if not isinstance(spec, dict) or set(spec) != {
        "workspace",
        "manifest",
        "entrypoints",
        "rebuildable",
    }:
        raise ValueError("invalid check specification")
    base = input_path.parent
    workspace = declared_path(base, spec["workspace"])
    manifest_path = declared_path(base, spec["manifest"])
    if not workspace.is_dir() or workspace.is_symlink():
        raise ValueError("workspace is unavailable")
    manifest = load_json(manifest_path)
    if not isinstance(manifest, dict) or set(manifest) != {
        "files",
        "dependencies",
        "versions",
    }:
        raise ValueError("invalid manifest")
    files = manifest["files"]
    if not isinstance(files, list) or not files:
        raise ValueError("invalid files")
    seen = set()
    missing, mismatched, restored = [], [], []
    for row in files:
        if not isinstance(row, dict) or set(row) != {"path", "sha256", "size"}:
            raise ValueError("invalid file row")
        path = str(relpath(row["path"]))
        if (
            path in seen
            or not re.fullmatch(r"[0-9a-f]{64}", row["sha256"])
            or isinstance(row["size"], bool)
            or not isinstance(row["size"], int)
            or row["size"] < 0
        ):
            raise ValueError("invalid file row")
        seen.add(path)
        found = safe_file(workspace, path)
        if found is None:
            missing.append(path)
        elif found.stat().st_size != row["size"] or digest(found) != row["sha256"]:
            mismatched.append(path)
        else:
            restored.append(path)
    deps = manifest["dependencies"]
    if not isinstance(deps, list):
        raise ValueError("invalid dependencies")
    dependency_missing = []

    def add_unique(items, value):
        if value not in items:
            items.append(value)

    for row in deps:
        if (
            not isinstance(row, dict)
            or set(row) != {"name", "requires"}
            or not isinstance(row["name"], str)
            or not isinstance(row["requires"], list)
        ):
            raise ValueError("invalid dependency row")
        if not row["name"].strip() or row["name"] != row["name"].strip():
            raise ValueError("invalid dependency row")
        for required in row["requires"]:
            if safe_file(workspace, required) is None:
                add_unique(dependency_missing, f"{row['name']}:{relpath(required)}")
    versions = manifest["versions"]
    if not isinstance(versions, list):
        raise ValueError("invalid versions")
    version_paths = {}
    for row in versions:
        if (
            not isinstance(row, dict)
            or set(row) != {"path", "version"}
            or not isinstance(row["version"], str)
            or not row["version"].strip()
            or row["version"] != row["version"].strip()
        ):
            raise ValueError("invalid version row")
        path = str(relpath(row["path"]))
        version_paths.setdefault(path, []).append(row["version"])
    conflicts = sorted(
        path for path, values in version_paths.items() if len(set(values)) > 1
    )
    entrypoints = spec["entrypoints"]
    if not isinstance(entrypoints, list) or not entrypoints:
        raise ValueError("invalid entrypoints")
    names = set()
    entry_missing = []
    runnable = []
    for row in entrypoints:
        if (
            not isinstance(row, dict)
            or set(row) != {"name", "path", "requires"}
            or not isinstance(row["name"], str)
            or not isinstance(row["requires"], list)
        ):
            raise ValueError("invalid entrypoint")
        if (
            not row["name"].strip()
            or row["name"] != row["name"].strip()
            or row["name"] in names
        ):
            raise ValueError("invalid entrypoint")
        names.add(row["name"])
        entry_path = str(relpath(row["path"]))
        required = [str(relpath(x)) for x in row["requires"]]
        if safe_file(workspace, entry_path) is None:
            add_unique(entry_missing, entry_path)
        for required_path in required:
            if safe_file(workspace, required_path) is None:
                add_unique(entry_missing, required_path)
        if (
            safe_file(workspace, entry_path)
            and not any(safe_file(workspace, x) is None for x in required)
            and not any(
                x in missing or x in mismatched for x in [entry_path, *required]
            )
            and not any(
                item.startswith(row["name"] + ":") for item in dependency_missing
            )
            and not mismatched
            and not conflicts
        ):
            runnable.append(row["name"])
    rebuildable = spec["rebuildable"]
    if not isinstance(rebuildable, list) or any(
        not isinstance(x, str) for x in rebuildable
    ):
        raise ValueError("invalid rebuildable")
    rebuildable = [str(relpath(x)) for x in rebuildable]
    if mismatched or conflicts:
        decision = "blocked"
    elif dependency_missing or entry_missing or missing:
        decision = "repair"
    else:
        decision = "ready" if len(runnable) == len(entrypoints) else "repair"
    return {
        "decision": decision,
        "manifest": {
            "checked": len(files),
            "restored": len(restored),
            "missing": missing,
            "mismatched": mismatched,
        },
        "dependencies": {"missing": dependency_missing},
        "entrypoints": {"missing": entry_missing},
        "conflicts": conflicts,
        "rebuildable": rebuildable,
        "runnable": runnable,
    }


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    args = parser.parse_args(argv)
    try:
        print(json.dumps(check(args.input), ensure_ascii=False, separators=(",", ":")))
        return 0
    except (OSError, ValueError, TypeError, json.JSONDecodeError, RecursionError):
        print("invalid restore receipt", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
