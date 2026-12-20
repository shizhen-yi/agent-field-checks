# Cut Credits format

Input is a JSON object with `assets`, `shots`, `selected`, and optional `baseline`.

An asset has an id, label, source, credit, and reviewed boolean. A shot has an id, title, and version list. Each version has id, file, revision, and asset IDs. `selected` maps every shot ID to its adopted version ID. The checker compares the active asset set with the optional baseline and reports `ready`, `changes_detected`, or `review_required`.

This is an evidence and handoff check. It does not inspect media pixels, decide copyright or license terms, or prove that a source is authorized.

## From FrameLog

Prepare a small handoff, keeping private notes and media outside this file. This is a separate interchange format. For each shot copy its id, title and candidate versions. Map its selectedVersionId to selected[shot id]. Copy the old selection to baseline before the swap. Keep both versions available. For each version map refs to assets, use a filename without folders and record the positive revision number in the handoff. Copy only id, label, source, credit and reviewed from the asset list. Resolve empty source fields or use an explicit pending label with reviewed set to false.

With a full baseline, credit_delta reports lines added, removed and retained, grouped by the exact source and credit pair. Without a baseline it returns null. Any unreviewed active asset takes priority over a selection change. Treat all credit lines as provisional until reviewed.

## 从 FrameLog 换镜

只摘录交接所需的字段。把每镜的 selectedVersionId 写入 selected，换版前的选择写入 baseline，保留新旧候选。版本的 refs 对应 assets，版本号 revision 填正整数，文件只写文件名。不要导出私密备注、提示词或媒体。未核对的素材必须标记 reviewed 为 false。

脚本按来源和署名整行去重，列出新增、撤下和保留项。另一镜还在用的音乐仍需保留。未提供完整旧版时请省略 baseline，差异将显示为空值。存在待核对项时，先处理来源再交付。

## Review a cut

Run these commands in the Skill directory with Python 3.9 or later.

```sh
python3 scripts/check.py --explain examples/cue-hold.json
python3 scripts/check.py --review examples/cue-keep.json > review.html
python3 scripts/check.py --review-zh examples/cue-keep.json > review-zh.html
python3 scripts/check.py --credits examples/cue-keep.json
```

Use fresh output paths. Shell redirection can truncate an existing file even when a command returns no text.

| Input | Opening photograph | Night Bus uses | Draft |
| --- | --- | --- | --- |
| `cue-hold.json` | Checked, but source pending | S01 and S02 → S02 | Held |
| `cue-keep.json` | Route Archive | S01 and S02 → S02 | Three lines |
| `cue-drop.json` | Route Archive | S01 and S02 → none | Two lines |

Only versions in `selected` can block a draft. Every active asset needs `reviewed: true`. Explicit whole-field placeholders in either source or credit also count as unreviewed. Examples include `source pending`, `credit pending`, `TBD`, `来源待确认` and `署名待补`. The finite vocabulary is in `_PENDING`. This comparison uses Unicode NFKC, case folding and collapsed whitespace. A longer name such as `Pending Light Studio` passes this check. Unknown wording still needs human review. The original strings determine credit identity, without case or width folding.

- The default JSON keeps the existing fields. `unreviewed_assets` includes active placeholders. Its credit lists are provisional while review is required. A valid check or HTML report returns 0 even if a record needs review.
- `--explain` adds `explanation.issues` with asset IDs, affected current shots and reasons. `explanation.lines` lists active pairs in first-use order and then retired pairs. Within a line, shot IDs appear once in input order. If `baseline` is absent, `status` is `current` and `previous_shots` is null. An empty array means a known cut has no uses.
- `--review` and `--review-zh` produce script-free HTML for printing. Reports include original source and credit text, shot IDs and unresolved asset IDs. Titles, actual filenames, candidate details and unused records are excluded. Previously selected lines may still appear. Review the result before sharing.
- `--credits` emits just the supplied credit text, one UTF-8 line per active source and credit pair in first-use order. Identical text from different sources appears twice. It does not add license terms or reconstruct a cue sheet. When `explanation.text_blocked_by` is `review_required`, `no_active_credits` or `unsafe_credit_line`, this mode emits no stdout, writes the reason to stderr and exits 1. Control characters and line separators cannot be pasted as a single line.
- Invalid input or unsupported arguments return 2. Extra fields, duplicate JSON keys and partial baselines are rejected.

### FrameLog 0.3.0

In the studio, choose **Handoff → Save credit check JSON**. Run the same commands on that JSON. Its shot numbers and `.ref` files are aliases, and revisions follow candidate order. A complete saved baseline is needed for a before/after comparison. A current-only file still works. Do not supply the private project backup. The two applications distribute their own versions. Check which copy you run.

### 中文复核

上面的三个虚构例子依次展示来源待核、补齐来源后配乐仍在、最后一处引用消失。在镜头台选「交接清单 → 下载署名核对 JSON」。缺少完整基线时文件名为 `current-credits.json`，此时只报告当前引用。请勿使用私用备份。

`--explain` 标出待核字段及受影响的镜头，`--review-zh` 生成中文核对页，`--credits` 按首次使用顺序输出署名草稿。来源和署名完全相同才合并。不同来源的同名署名会出现两次。待核、没有有效署名行或署名含换行等控制字符时，文字模式返回 1，不输出半份草稿。输入无效返回 2。网页和 JSON 正常生成返回 0，仍要看检查结论。请把输出保存到新文件，以免覆盖已有内容。
