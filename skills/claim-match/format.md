# Claim Match input

The checker accepts one JSON object with exactly `products`, `claims` and `images`.

`products` is an array of objects with unique `sku` strings and an `attributes` object. Attribute values are nonblank strings with explicit units encoded in the field name where applicable. `claims` is an array with unique `id`, `sku`, `field`, `value`, `text` and `lang` (`en` or `zh`). `images` is an array with unique `id`, `sku`, `visible` (an array of exact labels) and `packaging` (an array of exact labels). All strings are nonblank and have no surrounding whitespace.

The checker treats structured product data as the source of truth. A claim is `supported` when its field and value exactly match the SKU attribute. A claim is `contradicted` when the SKU has the field with a different value. A missing field or a claim about an accessory or package item that is absent from the human annotation is `unverified`. An image annotation is a human label, not pixel recognition. The checker never infers a product from an image or translates a title.

The result is `ready` when every claim is supported, `reject` when any claim is contradicted, and `review` when no claim is contradicted but one or more claims are unverified. Each result includes the SKU, the field, the two values, source IDs and the reason. A claim targeting an unknown SKU is rejected. Products and claims must be nonempty lists.

For an exact SKU match the following additional checks apply. An `accessory` must have the exact label in `visible`. An item asserted as included in the box must use `packaging` and match that annotation. A `lid` value of `included` needs the label `lid` in `packaging`. Other fields use structured facts alone. A reviewer must extract all atomic claims and check their wording. The script never parses the free text. Do not submit a whole sentence as verified based on a single supported field.

每次提交至少一款商品和一条原子卖点。字段和值用字符串精确匹配。画面可见的配件填 `accessory`，声称随盒附送时填 `packaging`。带盖款还要人工确认包装标注中有盖子。中英文文案由人核对，脚本仅比较提取出的字段。
