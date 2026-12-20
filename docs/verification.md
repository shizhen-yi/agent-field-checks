# What changes the decision?

[Run the examples](../README.md) · [中文说明](../README.zh-CN.md) · [Full output](results.json)

Run `python3 tools/compare.py` from the repository root for all fifteen decisions. For one full trace, try `python3 tools/compare.py signal-panel demo`. The script runs local Python processes on the fictional examples. No model or host is required.

The [paired tests](../tests/test_field_regression.py) first check each original example against its saved output. They then change the evidence in a temporary copy and run the same command again. Assertions cover both the decision and the evidence behind it.

| Check | First change | Second change |
| --- | --- | --- |
| Restore Drill | Add an unlisted dependency. A clean inventory now needs repair. | Replace the conflicting inventory with the single-version one. The entrypoint clears review. |
| Claim Match | Change 450 to 500. Reject the claim. | Remove the visible straw label but keep the packing annotation. Ask for review. |
| Cut Credits | Mark an active source unchecked. Hold the handoff. | Revert to the old shot. The added credit disappears. |
| Idea Gate | Set all outcomes to unused. Stop the trial. | Mark every outcome unknown. The denominator becomes zero and the rate is undefined. |
| Signal Panel | Confirm at the exact expiry time with a live heartbeat. Reject it. | Lose the touch reading before a press. Reject the press and follow-up. |

`python3 -m unittest discover -s tests -v` runs these checks and the individual suites. `python3 tools/verify.py` checks the package bytes, extracts each ZIP and replays the examples from both source and package. This measures deterministic behavior on prepared inputs. It cannot measure model quality, user adoption, or how well a host extracts fields from a conversation.

## A closer look at the display

In [the disconnect trace](../skills/signal-panel/examples/demo.json), AG00 receives a heartbeat at 0 ms and a press at 100 ms. That press could have remained valid until 2000 ms. The 1000 ms heartbeat deadline arrives first. Reconnecting at 1100 ms and redrawing at 1300 ms cannot authorize the old press at 1400 ms. Inspect the six slot snapshots and the rejected final event.

The simulator advances every slot on each event, even when a different slot generated it. A fresh press identifier is necessary after interruption. A redraw records the intent to refresh the display. It cannot establish that the screen actually refreshed. No firmware, radio transport, board code or physical touch readings are included.

## 中文复核方法

先运行原始输入，再在临时目录修改证据，用相同的脚本核对结论与原因。上表每行对应两组对照。样例均为合成数据。命令行测试覆盖结构化输入，未测自然语言提取、宿主自动触发和真实用户使用效果。

- 恢复演练会独立检查入口依赖。清单外缺件时即使哈希全部吻合也需要修复。合成样例只在内存中导出文件，不执行恢复出来的程序。
- 商品核对区分画面可见与随盒附送。换镜核对只按采用的版本生成署名清单，授权需由人确认。
- 创意试验先保存判断门槛，再按人核对行为。未决不计入使用率分母，未决比例过高会暂缓。网页滑块只演示调整费用上限的后果，原始试验结果固定。
- 端侧回放中，按压原本到第 2000 毫秒才过期。心跳在第 1000 毫秒先超时。第 1100 毫秒重连、第 1300 毫秒重绘，都不能让第 1400 毫秒的旧确认生效。每个事件附有六个槽位的状态。这里没有接入开发板，不对触摸、通信或屏幕实际刷新作实机结论。

## One more reply

[Idea Gate tests](../tests/test_idea_explanation.py) check that the cost, sample and uncertainty gates still apply to both hypothetical endings. The four-person exercise starts at 2/3. A late reply can change the result to 3/4 or 2/4. The examples are alternatives. No observed data are updated. A separate boundary check retains a one-billionth overrun when the total crosses one trillion. The original 15 example outputs are unchanged.

## Cut Credits

[Credit review tests](../tests/test_credit_review.py) cover active and inactive placeholders, a missing baseline, removed lines, exact duplicate pairs, first use, escaped HTML and blocked text output. Run `python3 -m unittest discover -s tests -p 'test_credit*.py'`. The three additional [cue examples](../skills/cut-credits/format.md#review-a-cut) are separate from the original comparison set.

## Same litre, different packaging

The [six-row worksheet](../skills/claim-match/examples/multipack.csv) separates bottle count, individual volume, total volume and the retailer's grouping. Run [the tests](../tests/test_multipack.py) with `python3 -m unittest discover -s tests -p 'test_multipack.py'`. The workbook expects two matching rows, three with a contradiction and one held for missing evidence. A changed field can fail even when the total still matches. The cases are synthetic. These checks do not measure adoption or validate a real store.

## Packaging review

[Run the 32 cases](../eval/packaging/README.md) separately from the 15 original examples. The [tests](../tests/test_packaging_eval.py) check the fixed answer key against the Claim Match worksheet, enforce complete submissions and replay the two recorded responses. Two of the sixteen pairs keep all four labels unchanged. Scoring the supplied facts separately exposes details lost on rows that still receive the correct verdict.

The original command-line checks above operate on structured data. This separate exercise includes one direct-label run and one extraction run on fictional English text. No live shop, real orders or automatic Skill activation were tested.

## Did the source survive the handoff?

[Two extraction prompts](../eval/retention/README.md) tied on 24 new notes. Both kept all 52 stated quantities. This trial did not establish a prompt improvement. [Regression tests](../tests/test_retention.py) deliberately remove an entered size, invent one and replace another without changing the downstream verdicts.

[Source questions](../skills/claim-match/format.md#source-questions) address a different loss. Once a reviewer has entered a number, the questions file keeps it even when all four targets are held. The [CLI tests](../tests/test_follow_up.py) check partial records, conflicting totals, mixed products, separation from draft-only errors and invalid inputs. A checker cannot recover facts never entered.
