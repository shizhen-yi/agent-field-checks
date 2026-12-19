# Input format

The input is one JSON object whose paths are relative to the input file. `workspace` and `manifest` are local declarations only; the checker reads bytes and never executes a project.

```json
{
  "workspace": "workspace-gap",
  "manifest": "inventory.json",
  "entrypoints": [{"name": "export", "path": "project/export.json", "requires": ["project/assets/cover.txt"]}],
  "rebuildable": ["project/assets/cover.txt"]
}
```

The manifest has `files`, `dependencies`, and `versions`. Each file row has a relative `path`, lowercase SHA-256 `sha256`, and byte `size`. Each dependency row has a `name` and `requires` array of relative paths. Each version row has a relative `path` and a version string. The checker does not trust a path, execute an entrypoint, or infer dependencies from source code.

The result uses `ready`, `repair`, or `blocked`. `manifest.missing` and `manifest.mismatched` contain relative paths. `dependencies.missing` contains a dependency name and relative path. `entrypoints.missing` independently contains missing entrypoint or `requires` paths, even when `dependencies` is empty. `conflicts` contains paths with more than one declared version. `runnable` contains only declared entrypoint names whose path and direct requirements are present, whose declared bytes match, and whose manifest has no version conflict. Empty or whitespace-only entrypoint names and versions, duplicate entrypoint names and non-canonical paths are invalid.

中文范围与限制：工具只读取输入 JSON、工作区文件和哈希声明，输出 `ready`、`repair` 或 `blocked`；不会运行入口、导入项目模块、联网、修复文件或推断未声明的依赖。`entrypoints.missing` 会独立复核入口的 `path` 和 `requires`，所以清单依赖列表漏写时也不会误报 `runnable`。`ready` 只代表这组本地合成字节通过校验，不代表真实应用启动、外部服务可用或迁移完整。

Provide at least one entrypoint. Use portable relative paths with forward slashes. Each component may be 1 to 160 Unicode characters, including Chinese names, but must not contain control characters, platform separators, reserved Windows device names, or trailing spaces/dots. Size and digest cover only files in the inventory. Additional dependencies are checked for presence.

至少声明一个入口。相对路径用正斜线分隔，每段限 1 至 160 个 Unicode 字符，支持中文文件名；仍拒绝控制字符、平台分隔符、Windows 保留设备名以及以空格或点结尾的段。清单外依赖只检查存在性。

A relative path such as `项目/导出 2.json` works in the manifest and entrypoint declarations. Use the same spelling in both places. Preserve the file's original Unicode normalization. Host filesystem limits still apply.

清单与入口声明可以写 `项目/导出 2.json`，两处拼写需一致。保留原文件名的 Unicode 形式。路径长度仍受所在文件系统限制。

## Find the first broken field

From the unpacked directory, run `python3 scripts/check.py --explain examples/demo.json`. This valid example returns `repair` and points to a missing dependency and entrypoint requirement. The program reads files locally and never applies the suggested changes.

On malformed input, the command exits with code 2. Standard output stays empty. With `--explain`, standard error contains a JSON object such as the following, for a negative byte count in the first inventory row.

```json
{"error":"invalid_input","field":"manifest.files[0].size","problem":"is not a valid byte count","fix":"use a non-negative integer"}
```

Indexes start at zero. Syntax errors report a line and column. For duplicate keys, inspect the indicated document. Recheck after each fix. Without the flag, invalid receipts still print `invalid restore receipt`. Incorrect command-line arguments use the usual help text.

A well-formed receipt exits with code 0. Inspect `decision` even when the process succeeds. For example, two conflicting versions produce `blocked`. With `--explain` the normal result gains an `explain` array. The new diagnostic messages omit submitted values. **Keep the full result local.** The original receipt can still contain relative paths, version conflicts and entrypoint names.

## 定位第一处错误

在解压目录运行 `python3 scripts/check.py --explain examples/demo.json`，可以看到为什么缺少封面会影响导出。脚本只读，不会自动修改或执行项目。

格式有误时退出码为 2，诊断写入标准错误。`manifest.files[0].size` 指清单第一条文件记录的字节数，数组从 0 开始编号。逐项修正后重跑。JSON 语法错误会提示行列，重复键会指明要检查的文档。省略参数仍显示原有的简短提示。

格式正确时退出码为 0，仍要检查 `decision`。版本冲突会得到 `blocked`。新增说明不回显输入值，完整结果仍可能含相对路径和入口名称，请保留在本地。
