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
