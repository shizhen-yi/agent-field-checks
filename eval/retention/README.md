# Does a longer prompt keep the missing numbers?

[What went missing the first time](../packaging/README.md) · [24 fresh notes](cases.jsonl) · [Try a source question](https://shizhen-yi.github.io/shizhen-yi/field-checks/litre.html?case=hold)

In the earlier trial, the extraction run dropped 180 mL and 40 mL. Both offers lacked packaging evidence, so the verdicts still matched. We tried asking the model to read one column at a time and recheck every blank.

**It was a tie.** On 24 new fictional English offers, both instructions preserved all 52 stated quantities and left the other 44 numeric cells empty. This includes eight explicit bottle sizes in offers with unknown manufacturer grouping. Neither run lost, changed or invented a number. We did not reproduce the original failure here.

| Prompt and original response | Exact rows | Source cells | Derived verdicts |
| --- | ---: | ---: | ---: |
| [Original](../packaging/extract.txt) · [A](run-a.csv) | 24/24 | 120/120 | 96/96 |
| [Column recheck](separate.txt) · [B](run-b.csv) | 24/24 | 120/120 | 96/96 |

## Try it

Send the [shared rules](../packaging/rules.txt), [inputs](cases.jsonl) and one prompt to a new chat. Save just its CSV as `mine.csv`. Use a different chat for the other prompt. Keep the key, scores and repository out of the model's context.

Run from this directory in a checkout of the project with Python 3.9+. The script reuses the [existing CSV parser and checker](../packaging/score.py).

```sh
python3 score.py run-a.csv
python3 score.py run-b.csv
python3 score.py mine.csv
```

A clean response exits 0, a source discrepancy exits 1 and an invalid file exits 2. Check `errors` for expected and returned values. To see why the distinction matters, copy `run-a.csv` and erase the bottle size in M374. All 96 verdicts still match. One source value is now missing.

## What the test can tell us

We fixed the [plan](plan.md), cases, instructions and [key](key.csv) before running. Two new Codex sessions each received the same ordered notes and one prompt. A [third reader](read.csv) independently transcribed the evidence. Their CSVs are byte-identical to the key. The sessions shared a workspace, with instructions restricting file access. The exact inherited model build and sampling settings were not recorded. AI prepared the cases and key. No human panel reviewed them.

All products here are uniform. The set deliberately includes incomplete grouping, old offers and total-only labels. It has no visual inputs or real supplier records. One run per method cannot establish which prompt is more reliable. The original 32 cases remain unchanged. The new `--follow-up` export preserves quantities already in a worksheet. It cannot recover a fact omitted before entry.

## 中文复核

两组英文提取指令各试一次，24 行都完整。两组都保留了来源明确写出的 52 个数字，没有补造其余 44 个空格。本轮未复现前次遗漏，也没测出加长提示词的优势。复制一份回答，删去 M374 每瓶 70 毫升的记录，再评分。96 项判断仍会全部相符，资料检查会报出遗漏。
