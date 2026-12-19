# Idea Gate input

The checker accepts exactly `idea`, `gate` and `observations`.

`idea` is a nonblank label. `gate` contains `min_samples` (positive integer), `min_success_rate` (number from 0 to 1), `max_cost` (nonnegative number) and `max_unclear` (number from 0 to 1). Each observation has a unique `id`, a nonblank `person`, `interest` (`high`, `low` or `unclear`), `behavior` (`used`, `not_used` or `unclear`), a nonnegative numeric `cost`, and a non-empty `evidence` array of short strings. Numbers must be finite and within the checker’s representable range; decimal costs are compared exactly, so `0.1 + 0.2` is not treated as greater than `0.3`.

People are counted once. If one person appears more than once, the observation with the greatest id is the current record and earlier records are kept in the output `superseded` list for audit. `cost` is a per-person rolling cumulative-cost snapshot, not a single-event fee: a later snapshot may stay flat or increase, but may never decrease. Total cost includes the latest snapshot for each person. Interest is not behavior. The denominator is the number of unique people with `used` or `not_used` behavior. `unclear` behavior is excluded from the success rate but counted for the uncertainty ratio.

Decision rules are fixed before looking at the sample. If total current cost exceeds `max_cost`, return `stop`. If there are fewer than `min_samples` decided people or the uncertainty ratio is greater than `max_unclear`, return `unclear`. Otherwise return `pilot` when the exact success rate is at least `min_success_rate`, and `stop` when it is below the threshold. High interest cannot override failed behavior. Results include the calculation, current and superseded observation IDs, never private prose.

中文补充：`cost` 不是本次事件收费，而是每个用户截至该条 observation 的滚动累计成本快照。后来的快照只能持平或增加，不能用较小数字冲掉之前的投入。比较费用使用十进制定点语义，`0.1 + 0.2` 与上限 `0.3` 会正确视为相等；无穷大、NaN 和溢出数值直接拒绝。被同一用户较新记录覆盖的旧 observation ID 会在 `superseded` 中保留，便于复核。

Cost and rate inputs support at most nine decimal places. Each cost and budget may be at most one trillion. The input gate records the plan. To establish when it was agreed, keep a dated copy outside this tool.

同一人只用编号最大的记录。按明确使用人数除以已明确是否使用的人数计算使用率，未决占比以全部去重人数为分母。费用超限先停，样本不足或未决过多时暂缓。金额和比率最多九位小数，单笔快照与预算上限均为一万亿。请在试验前另存带日期的门槛记录。
