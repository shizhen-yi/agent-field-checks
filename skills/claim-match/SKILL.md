---
name: claim-match
description: Check product claims against exact SKU facts and human image annotations before publishing.
metadata:
  version: "1.0.0"
---

# Claim Match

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

中文提示

每条卖点只绑定一个 SKU。先核对结构化参数，再核对同款图片的人工标注。带盖、包装内含配件等说法缺少同款证据时只能 `review`，串用另一款参数或明确写错时为 `reject`。脚本不识别像素，也不替人判断译文或安全性能。
