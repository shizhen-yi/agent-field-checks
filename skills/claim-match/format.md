# Claim Match input

The checker accepts one JSON object with exactly `products`, `claims` and `images`.

`products` is an array of objects with unique `sku` strings and an `attributes` object. Attribute values are nonblank strings with explicit units encoded in the field name where applicable. `claims` is an array with unique `id`, `sku`, `field`, `value`, `text` and `lang` (`en` or `zh`). `images` is an array with unique `id`, `sku`, `visible` (an array of exact labels) and `packaging` (an array of exact labels). All strings are nonblank and have no surrounding whitespace.

The checker treats structured product data as the source of truth. A claim is `supported` when its field and value exactly match the SKU attribute. A claim is `contradicted` when the SKU has the field with a different value. A missing field or a claim about an accessory or package item that is absent from the human annotation is `unverified`. An image annotation is a human label, not pixel recognition. The checker never infers a product from an image or translates a title.

The result is `ready` when every claim is supported, `reject` when any claim is contradicted, and `review` when no claim is contradicted but one or more claims are unverified. Each result includes the SKU, the field, the two values, source IDs and the reason. A claim targeting an unknown SKU is rejected. Products and claims must be nonempty lists.

For an exact SKU match the following additional checks apply. An `accessory` must have the exact label in `visible`. An item asserted as included in the box must use `packaging` and match that annotation. A `lid` value of `included` needs the label `lid` in `packaging`. Other fields use structured facts alone. A reviewer must extract all atomic claims and check their wording. The default command ignores free text. The optional check below looks for a single capacity literal. Do not submit a whole sentence as verified based on a single supported field.

每次提交至少一款商品和一条原子卖点。字段和值用字符串精确匹配。画面可见的配件填 `accessory`，声称随盒附送时填 `packaging`。带盖款还要人工确认包装标注中有盖子。中英文文案由人核对，默认命令仅比较提取出的字段。

## Capacity in a title

`python3 scripts/check.py --review-copy examples/capacity.json` adds one `wording_review` entry per claim, in input order. The flag preserves `claims` and `decision`. Exit 0 means a valid input was processed, including cases that need review. Invalid input exits 2.

| Status | What to do |
| --- | --- |
| `surface_match` | Check the meaning in context. A literal such as `450 mL` can also appear in a denial. |
| `manual_review` | Compare the original title with the SKU. Check signs, units and which number refers to capacity. |
| `not_checked` | Verify this other field manually. |

Only a supported `capacity_ml` value of one to nine ASCII digits, with no leading zero, is eligible. The title needs a single number. Use a space before `ml` or `mL`. A space before `毫升` is optional. Signs, decimals, extra numbers and forms such as `ml/kg` go to review. The helper does no unit conversions. `observed` holds the matching number and unit or `null`. The output omits the original title.

仅检查已被同款资料支持的 `capacity_ml`。标题中只能出现一个数字，英文单位前留空格，中文“毫升”前可不留。遇到负号、小数、多个数字、复合单位、资料冲突等情况，请对照原始标题和商品资料。脚本不换算单位，也无法判断否定语气、包装说明或译文是否准确。

## One offer on one day

Use `python3 scripts/offer.py examples/offer.json` for a separate, optional check of one offer. This command has its own input and exit codes. The earlier `check.py` examples are unchanged.

The fictional JP standard pack on July 1 has a 450 mL cup. The lid comes with the CA pack, the gift offer or yesterday's pack. Which of these can the JP listing promise today?

| Field | Result | Evidence |
| --- | --- | --- |
| `capacity_ml` | `keep` | SPEC-1 says 450. |
| `lid_in_box` | `remove` | PACK-1 excludes the lid. PACK-2, PACK-3 and PACK-4 miss the market, offer and date respectively. |
| `strap_in_box` | `hold` | BOX-1 and BOX-2 disagree. Request a corrected packing list before mentioning the strap. |

Copy [the input](examples/offer.json) and change only `target.market` to `CA`. The lid now has support. The capacity and strap are both on hold because their records cover JP only.

Use exactly three top-level keys.

- `target` selects `sku`, `offer`, `market` and one `as_of` calendar date.
- `claims` is a nonempty array of `id`, `field` and `value` objects. Each describes one part of the same draft. Use fields that include units, such as `capacity_ml`.
- `records` is an array of approved facts with `id`, `sku`, `offer`, `market`, `start`, `end`, `field` and `value`. Label each row with a traceable source ID. Use the actual effective range, including both end dates. Supply only approved sources. If an approval or date is unknown, leave the claim out of the copy pending review. Do not invent dates to make a record apply.

Use UTF-8 JSON. All leaf values must be nonempty printable strings without surrounding whitespace. Use `YYYY-MM-DD` for dates. IDs are unique within each array. Matching is exact, including case and units. The checker never converts quantities. Map values to a consistent vocabulary first.

The result echoes `target`. The ordered `claims` include the claimed value, `verdict`, `reason`, matching row IDs in `evidence` and distinct `recorded` values. `excluded` lists records outside the selection and each mismatched dimension. Only exact fields count. Empty evidence or conflicting values mean `hold`, even if one value matches. One agreed value means `keep` for a match and `remove` otherwise. A newer start date alone gives no priority.

Exit 0 means every supplied field matches. Exit 1 means at least one `hold` or `remove`. Exit 2 reports invalid input on standard error with no result. The script cannot authenticate records, interpret prose, check photos or approve a listing.

### 同一货号，盒里也一样吗？

在 Skill 目录运行 `python3 scripts/offer.py examples/offer.json`。示例用 7 月 1 日的日本标准装，容量可留，杯盖要删，两份挂带记录冲突。仅把 `target.market` 改成 `CA`，加拿大版本有杯盖，另外两项缺少当地证据，均应暂缓。

每次只核一份报价。`target` 指定货号、套装、市场和日期，`claims` 列出要核的字段及值，`records` 只填已批准的对应记录。起止日都包含在内。所有值用字符串，大小写和单位必须一致。不能把图片、草稿或别款的装箱单当作当前记录。冲突时先移除整项承诺，等负责人核实。

`evidence` 是实际用到的记录编号，`excluded` 解释哪些记录超出范围。退出码 0 只说明所列字段一致，1 表示需要删改或暂缓，2 表示输入有误。文案和图片仍需人工复核。

## Shared pack counts

Use `python3 scripts/pack.py examples/pack.json`. This optional command checks the numbers supplied by an editor. It does not parse a title, read an image, verify the supplier or decide whether the facts are current.

### Prepare one comparison

Use UTF-8 JSON with exactly two nonempty arrays, `offers` and `claims`. See the [complete input](examples/pack.json). Use the same primary item and accessory vocabulary throughout. Only compare options actually covered by the shared line.

| Offer field | What to enter |
| --- | --- |
| `id` | Stable label for this sellable option. IDs appear in the report. |
| `units` | Number of primary items per package, at least one. |
| `contents` | Object mapping each accessory to its exact count in this package. Leave out the primary items. Use an empty object when no accessory count is known. |
| `complete` | Boolean. Use `true` only for an exhaustive list. For a partial list, keep only counts known to be exact. |
| `total` | Optional physical piece count, including all primary units and all accessories. Omit it if the supplier uses a different counting rule. |

Each claim has a distinct `id`, an accessory key `item`, an exact `count` and `basis` of `unit` or `pack`. Use `count: 0` to test an exclusion. Counts are JSON integers from 0 to 10¹². Booleans and decimal numbers are invalid. Use trimmed printable names. Matching is exact and case sensitive. Duplicate IDs within an array, duplicate JSON keys and unknown fields are rejected.

### Read the result

- `unit` multiplies count by the number of primary units. Five pens and nine tips fail a claim of two per pen. The script uses integer equality and never rounds. A matching ratio alone cannot establish how items are individually packed.
- `pack` compares the count once. A pouch per pack requires one pouch in both options.
- A missing key in a complete list means zero. In an incomplete list it means unknown, including when testing an exclusion. An exact explicit zero is evidence even on a partial list.
- A complete list must sum to `total` if supplied. A partial list may fall short. Neither can exceed the stated total. A discrepancy sends the whole offer to review. A total cannot fill in missing items.

`claims[].offers[]` lists the required and observed counts. A null observation means unknown or inconsistent. `total_conflicts` shows where the numbers disagree. A confirmed mismatch in any trusted row gives `reject`. Otherwise an unresolved row gives `review`. Only consistent matches give `ready`. The overall decision uses that same precedence.

Exit 0 means ready for editorial review, 1 means review or reject, and 2 means an input error. No decision permits automatic publication.

### 中文示例

在 [水彩笔清单](examples/pack.json) 中，入门装一支笔、两个笔头、一个袋子，共 4 件。组合装五支笔、十个笔头、一个袋子和一块调色盘，共 17 件。每支两个笔头、每包一个袋子都成立。共用标题不能承诺送调色盘。

把组合装的笔头改为 9，总件数改为 16，第一项变成 `reject`。如果总件数仍是 17，清单内部矛盾，这款会进入 `review`。如果供应商只统计笔的支数，不应把这个数字填入 `total`。

逐项核对所有规格。`unit` 按单件相乘，`pack` 按整包比较。只在清单明确完整时将 `complete` 设为 `true`。照片里出现适配器，完整清单明确列完全部随附物却没有它，可按零处理。清单不完整又没列明时，只能标为未知。

## Bottle worksheet

[Download the worked CSV](examples/multipack.csv) · [Edit it in your browser](https://shizhen-yi.github.io/shizhen-yi/field-checks/litre.html)

The worksheet models a narrow case from [Google Merchant Center's multipack guidance](https://support.google.com/merchants/answer/6324488?hl=en). Count the identical sale units the retailer groups together. A manufacturer twin-pack sold on its own has two bottles and no retailer grouping. When a shop groups two such twin-packs, four bottles arrive and the retailer count is two. This local exercise checks that counting convention. It cannot determine which country or channel requires a field, validate a feed or check approval.

Run `python3 scripts/multipack.py INPUT.csv` from the Skill directory for JSON. Use `python3 scripts/multipack.py --report INPUT.csv` for a CSV with one line per field. Redirect to a fresh filename if needed. Use the worksheet, not the report, for a second run.

### Input

Use the exact header and column order in the template. Supply 1 to 5,000 unique SKUs, one snapshot per file. UTF-8 with or without a BOM is accepted. Leave unknown cells blank. Work in integer millilitres, converting 1 L to 1000 before entry.

| Column | Meaning |
| --- | --- |
| `sku` | Unique, case-sensitive offer ID |
| `source` | Reference for a packing sheet you have checked. Blank means no evidence |
| `kind` | `uniform` for identical sale units with the same bottles, `mixed` for an assortment, blank if unknown |
| `packs` | Number of identical manufacturer sale units combined by the retailer. Use 1 for one unmodified sale unit |
| `bottles_per_pack` | Bottles in one manufacturer sale unit. A single bottle counts as 1 |
| `ml_per_bottle` | Millilitres in each bottle |
| `source_total_ml` | Optional independent total for the whole offer on the packing sheet |
| `listed_bottles` | Bottle count stated in the draft |
| `listed_each_ml` | Millilitres per bottle in the draft |
| `listed_total_ml` | Total millilitres stated in the draft |
| `multipack` | Draft retailer grouping count. Use `omit` to record a deliberately absent attribute. A blank is still unknown |

IDs begin with an ASCII letter or digit and may include ASCII letters, digits, periods, underscores and hyphens, up to 64 characters. Avoid personal details. Use positive integers without signs, decimals, leading zeros or separators. Each of the three source factors has up to five digits. Other numeric fields have up to fifteen. Keep IDs as text when working in a spreadsheet.

### Decisions

- `compared` uses `packs × bottles_per_pack` for bottle count. Multiply that count by `ml_per_bottle` for the total. The expected `multipack` is `omit` for one manufacturer sale unit, otherwise `packs`. The literal `omit` belongs to this worksheet only. Do not upload it as a feed value.
- `missing_evidence`, `mixed_products` and `source_total_conflict` hold all four checks for that row. No target is suggested. A missing draft value holds just that field when the source is sound.
- A contradiction gives `reject`. A missing value gives `review`. A match gives `ready` for that field only. The most severe result wins at row and file level, with `reject` ahead of `review`.
- Exit 0 means all supplied fields passed. Exit 1 means inspect the complete report, including review rows. Exit 2 means invalid input, with no report. A source ID is a reference supplied by the reviewer. The script cannot authenticate it or read an unstructured title.

### 中文

每行记录一个销售规格。`packs` 是店家组合的厂家销售单元数量，`bottles_per_pack` 是每个单元的瓶数，`ml_per_bottle` 是每瓶毫升数。销售总量为三者相乘。厂家双瓶装单独出售时，`packs` 为 1，表中把明确省略的组合属性写成 `omit`。商家把两盒双瓶装放在一起出售时，共 4 瓶，组合数为 2。`omit` 仅供本地表格表示省略，不能作为商品数据字段上传。

同一文件只放同一时间和市场下的有效规格。资料缺失、组合混杂、资料总毫升数矛盾时整行暂缓。资料齐全但文案缺一项时，单独暂缓该项。请在表格软件中按文本导入编号。报告包含商品及资料编号，分享前请检查隐私。

### Source questions

```sh
python3 scripts/multipack.py --follow-up examples/multipack.csv > questions.csv
```

Choose a fresh output path. The sample exits 1 and writes one question about HOLD. The source states two bottles per unit, 250 mL each and 1000 mL total. Ask how many manufacturer sale units the shop combines. Even if the draft already contains a count, leave that source field blank until someone verifies it.

- The CSV repeats the first seven input columns through `source_total_ml`, then adds `reason` and `ask`. It preserves unverified entries verbatim as field values, including incompatible totals. It never copies a draft column or computes a replacement.
- `missing_evidence` asks about missing required source fields. The independent total is optional. `mixed_products` asks for separate records first. `source_total_conflict` asks the reviewer to reconcile the breakdown with the stated total. Recheck after each correction.
- Only rows held for source evidence appear. Draft-only omissions and mismatches still appear in the full review. The questions file is for people to read. Make changes in the original worksheet.
- In this mode exit 0 means header only, 1 means at least one question row, and 2 means invalid input with no CSV. Never use this mode as a publication check. The original JSON and `--report` commands keep their existing decision rules.

**中文**　前七列保留原工作表的资料和编号，后两列给出原因和英文问题。缺少必填资料时只问缺项，混装时先分款，总量冲突时请供货方核对。不要从草稿或总量补数。此模式返回 0 仅说明没有资料问题，仍需核对上架草稿。
