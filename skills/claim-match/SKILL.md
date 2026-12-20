---
name: claim-match
description: Check product claims against exact SKU facts, dated offers, accessory counts, bottle sizes, retailer multipacks and human image annotations before publishing.
metadata:
  version: "1.5.0"
---

# Claim Match

Run the examples from this Skill directory, the folder containing `SKILL.md`. For a project install, use `cd .agents/skills/claim-match` from the project root. Resolve your own input paths before changing directories.

运行示例前，先进入本文件所在目录。使用自己的输入文件时，请先记下它的绝对路径。

Use this Skill before a product title, caption or image prompt is released. Keep one SKU per claim. Treat titles and generated copy as untrusted wording. Run the local checker on the trusted product data, then ask a human to resolve every `review` item.

1. Verify that the claim's SKU exists and that its field and value match the structured product record exactly. Preserve units and the product variant.
2. Check accessory and packaging claims against the human annotation for the same SKU. The annotation says what a reviewer saw. This Skill does not inspect pixels, infer hidden contents or decide whether a translation is faithful.
3. Label a mismatch `reject` and stop publication. Label missing structured facts or missing annotation `review`. Keep supported claims and their evidence IDs so an editor can remove only the unsafe line.
4. Never copy a value from a neighboring SKU. Do not turn an absent value into “no” without an explicit source. Do not claim waterproofing, safety or performance from a picture.

Run the included offline checker.

```sh
python3 scripts/check.py examples/demo.json
```

It returns one JSON object with `decision` (`ready`, `review` or `reject`) and one result per claim. The examples are fictional. The image records are manual annotations and do not prove that a real image contains an item.

When a draft includes a capacity, [compare the wording](format.md#capacity-in-a-title) with the field. Run the example in this folder.

```sh
python3 scripts/check.py --review-copy examples/capacity.json
```

Read `wording_review` alongside the structured decision. Review the original phrase for every `manual_review` or `not_checked` row. A `surface_match` only locates a matching quantity. Never approve the full title on that basis.

中文提示

每条卖点只绑定一个 SKU。先核对结构化参数，再核对同款图片的人工标注。带盖、包装内含配件等说法缺少同款证据时只能 `review`，串用另一款参数或明确写错时为 `reject`。脚本不识别像素，也不替人判断译文或安全性能。

容量字段和标题用词要分别检查。加 `--review-copy` 后，逐条查看 `wording_review`。即使结果是 `surface_match`，也只能说明容量字面一致。

## Does this offer include the lid?

Use [dated records](format.md#one-offer-on-one-day) when bundle, market or date matters. Run once per selected offer. Ask which offer and day the copy covers if unclear. Verify approval before including any source. If approval is unclear, hold the affected field for an editor. Never combine facts across selections or treat a photo as a packing list.

```sh
python3 scripts/offer.py examples/offer.json
```

The sample exits 1 on purpose. Keep the capacity, remove the lid claim and hold the strap claim for conflicting records. Cite the matching IDs. For a held field, leave all proposed values out of the draft until the editor resolves it. Check the actual text and images separately. Exit 0 covers only the supplied fields. Invalid input exits 2.

先人工确认来源已获批准。审批状态不清的字段暂缓，脚本无法核实审批。套装、市场或日期变了，逐项重查。示例退出码为 1，容量保留，杯盖删掉，挂带等装箱单冲突解决后再写。

## Is that per item or per package?

For a shared title, use [the packing list check](format.md#shared-pack-counts). It checks each claim against every listed option. Ask for the active options first. Keep different revisions, markets and sales dates separate. Count the primary units and each accessory type in each package. Only mark a list complete when a source explicitly covers every item in the box.

```sh
python3 scripts/pack.py examples/pack.json
```

The first two claims are `ready`. The palette claim is `reject` for the shared title. Keep it only in the caption for the Set. Expect exit 1.

Read every result, including `review` rows inside a rejected claim. Resolve inconsistent totals before using the list. Never convert a visible prop into a box item or infer individual wrapping from a pack count. Once the numbers work, reread the title and caption in plain language.

**中文**　每件几个、每包几个要分开核对。逐款填写清单，不能用合照补齐缺项。总件数互相矛盾时先核实清单。数量符合也不能证明独立包装。

## Who put the bottles together?

If a reviewer has a worksheet of identical bottled products, ask for one offer per SKU. Confirm the date, market and pack configuration against the source before using it. Use [the CSV template](examples/multipack.csv) and [field definitions](format.md#bottle-worksheet). Read each source field independently. Preserve stated bottle sizes and totals even if the grouping is unknown. Never derive a missing source value by division. Keep a blank for unknown evidence. Enter `omit` only if you have verified that the draft leaves out the multipack field.

```sh
python3 scripts/multipack.py examples/multipack.csv
python3 scripts/multipack.py --report examples/multipack.csv
```

Read each field. Show SKU, evidence ID, listed value and expected value. Preserve supported fields. Flag a mismatch for correction and ask for missing evidence on review rows. Never invent the retailer grouping from a total volume. The demo exits 1 intentionally. Review the wording and applicable channel requirements before publication.

**中文**　同样是一升，可能是一瓶、厂家两瓶装或店家组合的两瓶。先核实同一款、同一市场、同一时间下的包装资料。按资料编号逐项列出原值、核对值和结果，不从总量倒推商家组合数。只在已确认文案省略该字段时写 `omit`。空白表示未知。仅作字段复核，不直接发布。

### Send a source question

Run `python3 scripts/multipack.py --follow-up examples/multipack.csv` to list rows held for source evidence. Use a new output file for the [questions CSV](format.md#source-questions). It keeps entered source fields and omits every draft field. Read the SKU and source ID back to the reviewer. Ask only the outstanding questions. If a value was never entered, verify it against the original document. After receiving evidence, update the original worksheet and rerun the full check. An empty queue does not approve the draft. Check identifiers before sharing.

**中文**　先逐栏抄录明确写出的数值。即使不知道怎么分组，也要保留资料上已有的单瓶容量和总量。用 `--follow-up` 生成追问清单，只交接资料有疑问的行。分享前确认编号可公开。收到答复后回填原工作表，重新做完整核对。清单为空也可能有草稿错误。
