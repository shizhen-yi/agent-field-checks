# Idea Gate input

The checker accepts exactly `idea`, `gate` and `observations`.

`idea` is a nonblank label. `gate` contains `min_samples` (positive integer), `min_success_rate` (number from 0 to 1), `max_cost` (nonnegative number) and `max_unclear` (number from 0 to 1). Each observation has a unique `id`, a nonblank `person`, `interest` (`high`, `low` or `unclear`), `behavior` (`used`, `not_used` or `unclear`), a nonnegative numeric `cost`, and a non-empty `evidence` array of short strings. Numbers must be finite and within the checker’s representable range; decimal costs are compared exactly, so `0.1 + 0.2` is not treated as greater than `0.3`.

People are counted once. If one person appears more than once, the observation with the greatest id is the current record and earlier records are kept in the output `superseded` list for audit. `cost` is a per-person rolling cumulative-cost snapshot, not a single-event fee: a later snapshot may stay flat or increase, but may never decrease. Total cost includes the latest snapshot for each person. Interest is not behavior. The denominator is the number of unique people with `used` or `not_used` behavior. `unclear` behavior is excluded from the success rate but counted for the uncertainty ratio.

Decision rules are fixed before looking at the sample. If total current cost exceeds `max_cost`, return `stop`. If there are fewer than `min_samples` decided people or the uncertainty ratio is greater than `max_unclear`, return `unclear`. Otherwise return `pilot` when the exact success rate is at least `min_success_rate`, and `stop` when it is below the threshold. High interest cannot override failed behavior. Results include the calculation, current and superseded observation IDs, never private prose.

中文补充：`cost` 不是本次事件收费，而是每个用户截至该条 observation 的滚动累计成本快照。后来的快照只能持平或增加，不能用较小数字冲掉之前的投入。比较费用使用十进制定点语义，`0.1 + 0.2` 与上限 `0.3` 会正确视为相等；无穷大、NaN 和溢出数值直接拒绝。被同一用户较新记录覆盖的旧 observation ID 会在 `superseded` 中保留，便于复核。

Cost and rate inputs support at most nine decimal places. Each cost and budget may be at most one trillion. The input gate records the plan. To establish when it was agreed, keep a dated copy outside this tool.

同一人只用编号最大的记录。按明确使用人数除以已明确是否使用的人数计算使用率，未决占比以全部去重人数为分母。费用超限先停，样本不足或未决过多时暂缓。金额和比率最多九位小数，单笔快照与预算上限均为一万亿。请在试验前另存带日期的门槛记录。

## Can the last reply change the decision?

```sh
python3 scripts/check.py --explain examples/reply-pending.json
python3 scripts/check.py --explain examples/reply-yes.json
python3 scripts/check.py --explain examples/reply-no.json
```

Each file starts with the same five fictional observations. Record 5 replaces 1 for person A. Their latest cumulative cost is 4. B and A used the summary, C did not and D has yet to reply. Four expressed interest. Two of three known outcomes count as use. Total cost is 14.

| Current record for D | Confirmed uses / known outcomes | Pending | Decision |
| --- | --- | --- | --- |
| No reply yet | 2 / 3 | 1 / 4 | pilot |
| Confirmed use | 3 / 4 | 0 / 4 | pilot |
| Confirmed no use | 2 / 4 | 0 / 4 | stop |

The two alternate endings each add an observation with ID 6. Neither changes the rule. Require 3 known outcomes and a usage rate of at least 60%. Allow up to 25% pending and total cost up to 14.

- `explanation.current_ids` groups current event IDs by behavior. `superseded` identifies the older records.
- `checks` compares the cost, decided sample size, unresolved count and usage count with their thresholds. Required uses round up. Allowed unresolved people round down. With no known outcomes the rate and the usage test are null. The decision still applies cost first and then checks sample size and uncertainty.
- `if_all_reply` keeps the same people, costs and thresholds. It reports the two decisions if none or all of the pending people used the tool. `additional_uses_for_pilot` is the smallest number of pending people who must confirm use when **everyone** replies. Zero means none need to report use. Null means that even all of them could not qualify. With nobody pending, both results equal the current decision.
- Amounts under `checks.cost` are exact decimal strings. The CLI keeps JSON numbers in `metrics`. If converting an amount to a float loses precision, the result also has `exact_amounts` with both decimal strings. A valid calculation exits 0 for every decision. Invalid input exits 2.

## 最后一条回复能改变决定吗？

五条初始记录对应四个人，第 5 条替代第 1 条。两人确认使用，一人确认未用，还有一人没有回复。已知结果中有 2/3 使用，允许小范围试点。若最后一人也用过，结果为 3/4。若确认未用，结果为 2/4，低于预先约定的 60%。

`--explain` 会列出当前记录编号和四项门槛。`if_all_reply` 假设所有未决者都回复、人员和费用不变。`additional_uses_for_pilot` 表示其中至少几人需要确认使用。0 表示无需新增使用，`null` 表示全部使用也无法达到试点条件。`checks.cost` 用十进制字符串表示费用。若浮点数会丢失精度，结果另附 `exact_amounts`。输出没有姓名或笔记。请仅用真实行为更新自己的交接记录。
