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
