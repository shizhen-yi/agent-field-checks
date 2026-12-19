---
name: restore-drill
description: Check whether a restored workspace is complete, repairable, and runnable from a declared manifest
metadata:
  version: "1.1.1"
---

# Restore Drill

Run the examples from this Skill directory, the folder containing `SKILL.md`. For a project install, use `cd .agents/skills/restore-drill` from the project root. Resolve your own input paths before changing directories.

运行示例前，先进入本文件所在目录。使用自己的输入文件时，请先记下它的绝对路径。

Use this Skill after a project or workstation is restored from a manifest. The checker reads declared files and hashes, dependency paths, and version declarations. It never executes the restored project. A green manifest can still be unusable when an entrypoint dependency is absent.

1. Keep the manifest and workspace in a trusted local directory. Use a synthetic copy for reviews. The checker rejects absolute paths, `..`, symlinks, duplicate file rows and malformed hashes.
2. Separate four states. `ready` means every declared file matches and every declared entrypoint dependency exists. `repair` means a file or dependency is missing and the receipt names the gap. `blocked` means a hash mismatch or conflicting version declaration needs review. `rebuildable` records what a human may recreate, it does not claim the item was restored.
3. Read the result before opening or running anything. A missing dependency is evidence of a gap, not an instruction to fetch or execute code. Do not put private paths, credentials or raw transcripts into a manifest.

Run the offline checker with `python3 scripts/check.py examples/demo.json`. It returns JSON with a decision, counts, missing and mismatched paths, dependency gaps, version conflicts and runnable entrypoints. `ready` is a receipt for the declared synthetic checks only. It is not proof that an application starts or that an external service is reachable.

If a receipt fails to parse, rerun the command with `--explain`. On exit 2, read the field, problem and suggested fix on stderr. Ask for the missing evidence before changing a declaration. On exit 0, use `decision` and the optional notes in `explain`. Keep raw results local because they include paths and entrypoint names.

Use `format.md` for the input contract. The bundled workspaces and manifests are fictional. Keep the source manifest, recovered files and a human-approved repair receipt separate. A repeated check after a repair should change only the fields supported by the new files.

中文提示：清单完整不等于项目能运行。先核对文件哈希，再核对入口依赖、版本冲突和可重建项。脚本只读，不执行待验代码；`rebuildable` 只是待人工处理的清单。

需要定位错误时加上 `--explain`。修复建议仅供确认，原始输出含路径或入口名称，请勿直接公开。
