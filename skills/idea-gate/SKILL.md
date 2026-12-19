---
name: idea-gate
description: Evaluate a small idea against precommitted behavior, deduplicated people, cost and uncertainty gates.
metadata:
  version: "1.0.1"
---

# Idea Gate

Run the examples from this Skill directory, the folder containing `SKILL.md`. For a project install, use `cd .agents/skills/idea-gate` from the project root. Resolve your own input paths before changing directories.

运行示例前，先进入本文件所在目录。使用自己的输入文件时，请先记下它的绝对路径。

Use this Skill before polishing a concept into a product. Write the thresholds first, then collect observations with a stable person identifier. The purpose is to decide whether a small pilot has enough behavioral evidence, not to make a persuasive scorecard.

1. Count each person once using the highest event id. Keep interest and behavior separate. A person saying they like an idea is not an adoption.
2. Count `used` and `not_used` in the denominator. Keep `unclear` visible and calculate its share. Never silently turn an unclear observation into success or failure.
3. Include the current cost of every person in the cost cap. If the cap is exceeded, stop even when interest is high.
4. Apply the fixed thresholds in the input. Fewer decided people or too much uncertainty means `unclear`; enough evidence above the success rate means a limited `pilot`; a lower rate means `stop`.
5. Return the calculation and source observation IDs. Do not invent users, infer behavior from a comment, or move the goalposts after seeing results.

Cost is a rolling cumulative snapshot per person, not a single event charge. A later snapshot may stay flat or rise, never fall. Decimal boundaries are compared exactly, and older IDs remain visible in `superseded` for audit.

Run the local checker on fictional data.

```sh
python3 scripts/check.py examples/demo.json
```

中文提示

先写门槛再看结果。兴趣高不等于真的使用。按人去重，重复记录只保留编号较大的当前记录。已使用和未使用进入分母，未决样本单独计入不确定性。超过费用上限直接停止，样本不足只能 `unclear`。

费用字段表示每个用户截至该条记录的滚动累计成本快照，不是单笔收费；后续记录不能减少成本。费用用十进制定点比较，`0.1 + 0.2` 和 `0.3` 上限会正确相等；无穷大、NaN、溢出值及成本倒退都会被拒绝。被覆盖的旧记录 ID 会保留在 `superseded` 供核对。
