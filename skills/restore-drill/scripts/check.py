"""Read-only restore receipt checker for a declared synthetic workspace."""

import argparse
import hashlib
import json
import re
import sys
import unicodedata
from pathlib import Path, PurePosixPath

PORTABLE_COMPONENT = re.compile(r'^[^<>:"/\\|?*\x00-\x1f\x7f]{1,160}$')
WINDOWS_RESERVED = (
    {"CON", "PRN", "AUX", "NUL"}
    | {f"COM{number}" for number in range(1, 10)}
    | {f"LPT{number}" for number in range(1, 10)}
)


class DuplicateKey(ValueError):
    pass


class InputError(ValueError):
    """Safe, field-level input error used only by --explain."""

    def __init__(self, field, problem, fix):
        super().__init__(problem)
        self.field = field
        self.problem = problem
        self.fix = fix


def _pairs(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise DuplicateKey("duplicate JSON key")
        out[key] = value
    return out


def load_json(path, field="JSON document"):
    try:
        with path.open("r", encoding="utf-8") as handle:
            return json.load(
                handle,
                object_pairs_hook=_pairs,
                parse_constant=lambda _: (_ for _ in ()).throw(
                    ValueError("non-finite number")
                ),
            )
    except DuplicateKey:
        raise InputError(field, "contains a duplicate key", "remove the duplicate key")
    except json.JSONDecodeError as exc:
        raise InputError(
            field,
            "is not valid JSON",
            f"check JSON syntax at line {exc.lineno}, column {exc.colno}",
        )
    except UnicodeDecodeError:
        raise InputError(field, "is not valid UTF-8", "save the JSON as UTF-8")
    except ValueError as exc:
        if str(exc) == "non-finite number":
            raise InputError(
                field, "contains a non-finite number", "use a finite JSON number"
            )
        raise InputError(
            field,
            "contains an invalid number",
            "use standard JSON numbers within the supported range",
        )
    except RecursionError:
        raise InputError(
            field, "is too deeply nested", "use the flat schema in format.md"
        )
    except OSError:
        raise InputError(
            field if field == "input" else "input.manifest",
            "cannot be read",
            "check that the JSON file exists and is readable",
        )


def require_keys(row, field, *keys):
    if not isinstance(row, dict):
        raise InputError(field, "must be an object", "use the documented JSON object")
    for key in keys:
        if key not in row:
            raise InputError(
                f"{field}.{key}",
                "is missing",
                "add the required field with the type in format.md",
            )
    if len(row) != len(keys):
        raise InputError(
            field, "contains an unexpected key", "keep only " + ", ".join(keys)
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
    return not (
        not PORTABLE_COMPONENT.fullmatch(value)
        or any(unicodedata.category(ch) in ("Cc", "Cs") for ch in value)
        or value != value.strip()
        or value.endswith((".", " "))
        or value.split(".", 1)[0].rstrip().upper() in WINDOWS_RESERVED
    )


def safe_file(root, value, field):
    try:
        path = declared_path(root, value)
        return path if path.is_file() else None
    except (OSError, ValueError):
        raise InputError(
            field,
            "is not a readable local file path",
            "check the path and replace symbolic links with regular files",
        )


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
    spec = load_json(input_path, "input")
    require_keys(spec, "input", "workspace", "manifest", "entrypoints", "rebuildable")
    base = input_path.parent
    try:
        workspace = declared_path(base, spec["workspace"])
    except (TypeError, ValueError, OSError):
        raise InputError(
            "input.workspace",
            "must be a safe relative path",
            "use a relative path without .., an absolute prefix or a symlink",
        )
    try:
        manifest_path = declared_path(base, spec["manifest"])
    except (TypeError, ValueError, OSError):
        raise InputError(
            "input.manifest",
            "must be a safe relative path",
            "use a relative path to the manifest",
        )
    if not workspace.is_dir() or workspace.is_symlink():
        raise InputError(
            "input.workspace",
            "is unavailable",
            "point workspace to an existing directory",
        )
    manifest = load_json(manifest_path, "manifest")
    require_keys(manifest, "manifest", "files", "dependencies", "versions")
    files = manifest["files"]
    if not isinstance(files, list):
        raise InputError(
            "manifest.files", "must be an array", "provide one object per declared file"
        )
    if not files:
        raise InputError(
            "manifest.files", "must not be empty", "declare at least one restored file"
        )
    seen = set()
    missing, mismatched, restored = [], [], []
    for index, row in enumerate(files):
        field = f"manifest.files[{index}]"
        require_keys(row, field, "path", "sha256", "size")
        try:
            path = str(relpath(row["path"]))
        except (TypeError, ValueError):
            raise InputError(
                f"manifest.files[{index}].path",
                "must be a safe relative path",
                "use forward slashes and no absolute, parent or trailing-space components",
            )
        if path in seen:
            raise InputError(
                field + ".path",
                "duplicates an earlier file path",
                "keep one declaration per path",
            )
        if not isinstance(row["sha256"], str) or not re.fullmatch(
            r"[0-9a-f]{64}", row["sha256"]
        ):
            raise InputError(
                field + ".sha256",
                "is not a SHA-256 digest",
                "use 64 lowercase hexadecimal characters from the trusted inventory",
            )
        if type(row["size"]) is not int or row["size"] < 0:
            raise InputError(
                field + ".size",
                "is not a valid byte count",
                "use a non-negative integer",
            )
        seen.add(path)
        try:
            found = safe_file(workspace, path, field + ".path")
            if found is None:
                missing.append(path)
            elif found.stat().st_size != row["size"] or digest(found) != row["sha256"]:
                mismatched.append(path)
            else:
                restored.append(path)
        except OSError:
            raise InputError(
                field + ".path",
                "cannot be read",
                "check local file access before repeating the audit",
            )
    deps = manifest["dependencies"]
    if not isinstance(deps, list):
        raise InputError(
            "manifest.dependencies",
            "must be an array",
            "provide one dependency object per declared dependency",
        )
    dependency_missing = []

    def add_unique(items, value):
        if value not in items:
            items.append(value)

    for index, row in enumerate(deps):
        field = f"manifest.dependencies[{index}]"
        require_keys(row, field, "name", "requires")
        if not isinstance(row["name"], str):
            raise InputError(
                field + ".name", "must be a string", "use a short non-empty label"
            )
        if not isinstance(row["requires"], list):
            raise InputError(
                field + ".requires",
                "must be an array",
                "list the required relative paths",
            )
        if not row["name"].strip() or row["name"] != row["name"].strip():
            raise InputError(
                f"manifest.dependencies[{index}].name",
                "must be non-empty and trimmed",
                "use a short label without leading or trailing whitespace",
            )
        for required_index, required in enumerate(row["requires"]):
            try:
                required_path = str(relpath(required))
            except (TypeError, ValueError):
                raise InputError(
                    f"manifest.dependencies[{index}].requires[{required_index}]",
                    "must be a safe relative path",
                    "use a relative forward-slash path",
                )
            if (
                safe_file(
                    workspace, required_path, f"{field}.requires[{required_index}]"
                )
                is None
            ):
                add_unique(dependency_missing, f"{row['name']}:{required_path}")
    versions = manifest["versions"]
    if not isinstance(versions, list):
        raise InputError(
            "manifest.versions",
            "must be an array",
            "provide one path/version object per declaration",
        )
    version_paths = {}
    for index, row in enumerate(versions):
        field = f"manifest.versions[{index}]"
        require_keys(row, field, "path", "version")
        if (
            not isinstance(row["version"], str)
            or not row["version"].strip()
            or row["version"] != row["version"].strip()
        ):
            raise InputError(
                field + ".version",
                "must be a non-empty string",
                "use a version without surrounding whitespace",
            )
        try:
            path = str(relpath(row["path"]))
        except (TypeError, ValueError):
            raise InputError(
                f"manifest.versions[{index}].path",
                "must be a safe relative path",
                "use a relative forward-slash path",
            )
        version_paths.setdefault(path, []).append(row["version"])
    conflicts = sorted(
        path for path, values in version_paths.items() if len(set(values)) > 1
    )
    entrypoints = spec["entrypoints"]
    if not isinstance(entrypoints, list):
        raise InputError(
            "input.entrypoints",
            "must be an array",
            "provide one entrypoint object per runnable entry",
        )
    if not entrypoints:
        raise InputError(
            "input.entrypoints", "must not be empty", "provide at least one entrypoint"
        )
    names = set()
    entry_missing = []
    runnable = []
    for index, row in enumerate(entrypoints):
        field = f"input.entrypoints[{index}]"
        require_keys(row, field, "name", "path", "requires")
        if not isinstance(row["name"], str):
            raise InputError(
                field + ".name", "must be a string", "use a short non-empty label"
            )
        if not isinstance(row["requires"], list):
            raise InputError(
                field + ".requires",
                "must be an array",
                "list the required relative paths",
            )
        if (
            not row["name"].strip()
            or row["name"] != row["name"].strip()
            or row["name"] in names
        ):
            raise InputError(
                f"input.entrypoints[{index}].name",
                "has a blank, untrimmed or duplicate name",
                "use one unique non-empty entrypoint name",
            )
        names.add(row["name"])
        try:
            entry_path = str(relpath(row["path"]))
        except (TypeError, ValueError):
            raise InputError(
                f"input.entrypoints[{index}].path",
                "must be a safe relative path",
                "use a relative forward-slash path",
            )
        required = []
        for required_index, value in enumerate(row["requires"]):
            try:
                required.append(str(relpath(value)))
            except (TypeError, ValueError):
                raise InputError(
                    f"input.entrypoints[{index}].requires[{required_index}]",
                    "must be a safe relative path",
                    "use a relative forward-slash path",
                )
        complete = True
        if safe_file(workspace, entry_path, field + ".path") is None:
            add_unique(entry_missing, entry_path)
            complete = False
        for required_index, required_path in enumerate(required):
            if (
                safe_file(
                    workspace, required_path, f"{field}.requires[{required_index}]"
                )
                is None
            ):
                add_unique(entry_missing, required_path)
                complete = False
        if (
            complete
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
    if not isinstance(rebuildable, list):
        raise InputError(
            "input.rebuildable",
            "must be an array",
            "provide zero or more relative paths",
        )
    rebuildable_paths = []
    for index, value in enumerate(rebuildable):
        try:
            rebuildable_paths.append(str(relpath(value)))
        except (TypeError, ValueError):
            raise InputError(
                f"input.rebuildable[{index}]",
                "must be a safe relative path",
                "use a relative forward-slash path",
            )
    rebuildable = rebuildable_paths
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


def explain_result(result):
    """Add safe, field-only guidance for the opt-in CLI mode."""
    decision = result["decision"]
    notes = []
    if decision == "ready":
        notes.append(
            {"status": "ok", "message": "declared files and entrypoint checks passed"}
        )
    if result["manifest"]["missing"]:
        notes.append(
            {
                "field": "manifest.files",
                "problem": "declared files are missing",
                "fix": "retrieve the missing files from an approved source",
            }
        )
    if result["manifest"]["mismatched"]:
        notes.append(
            {
                "field": "manifest.files",
                "problem": "declared bytes do not match",
                "fix": "verify the source version and recover matching bytes",
            }
        )
    if result["dependencies"]["missing"]:
        notes.append(
            {
                "field": "manifest.dependencies",
                "problem": "required files are missing",
                "fix": "restore each dependency or mark it for human repair",
            }
        )
    if result["entrypoints"]["missing"]:
        notes.append(
            {
                "field": "input.entrypoints",
                "problem": "entrypoint or direct requirement is missing",
                "fix": "restore the missing path before treating the entrypoint as runnable",
            }
        )
    if result["conflicts"]:
        notes.append(
            {
                "field": "manifest.versions",
                "problem": "a path has conflicting versions",
                "fix": "choose one approved version before running the entrypoint",
            }
        )
    if decision == "blocked" and not notes:
        notes.append(
            {
                "status": "blocked",
                "message": "review the hash or version evidence before proceeding",
            }
        )
    result["explain"] = notes
    return result


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    parser.add_argument(
        "--explain",
        action="store_true",
        help="show which field to check and suggest a next step",
    )
    args = parser.parse_args(argv)
    try:
        result = check(args.input)
        if args.explain:
            result = explain_result(result)
        print(json.dumps(result, ensure_ascii=False, separators=(",", ":")))
        return 0
    except (OSError, ValueError, TypeError, RecursionError) as exc:
        if args.explain:
            if not isinstance(exc, InputError):
                exc = InputError(
                    "input",
                    "cannot be processed",
                    "check the input schema, local file permissions and path lengths",
                )
            diagnostic = {
                "error": "invalid_input",
                "field": exc.field,
                "problem": exc.problem,
                "fix": exc.fix,
            }
            print(json.dumps(diagnostic, separators=(",", ":")), file=sys.stderr)
        else:
            print("invalid restore receipt", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
