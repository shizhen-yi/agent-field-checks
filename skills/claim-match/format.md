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
