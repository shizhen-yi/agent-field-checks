# Where did 180 mL go?

[Inspect the two runs](https://shizhen-yi.github.io/shizhen-yi/field-checks/packing-test.html) · [Offline kit](https://shizhen-yi.github.io/shizhen-yi/field-checks/packing-test.zip) · [中文复核](#中文复核)

A shop offers six identical 180 mL bottles. Nobody can read how many factory packs it combined. In case **Q568**, an AI left the volume blank along with the pack counts. The checker correctly asked for a review on all four fields. Looking only at the verdicts would miss a lost fact.

## Try it with a fresh model

1. In the [browser grader](https://shizhen-yi.github.io/shizhen-yi/field-checks/packing-test.html#try), choose **Label directly** and download the text. Send that text alone to a new chat. Paste just the response CSV back into the grader. Save the report.
2. Repeat in a separate chat with **Extract facts**. The model reads the supply note. Claim Match calculates the expected quantities and checks the draft. Record the model version, settings and date if you compare runs.
3. Select a flagged case. Check the source fields and the four verdicts, then open its partner. The two drafts are identical. Only the evidence changes. If you can defend another label, [report the case ID and your reasoning](https://shizhen-yi.github.io/shizhen-yi/feedback/?project=agent-field-checks&task=claim-match&lang=en). Leave out real supplier and customer records.

The text downloads contain the [rules](rules.txt), either [direct](direct.txt) or [extraction](extract.txt) instructions, and [32 English inputs](cases.jsonl). Anyone can inspect the keys in this repository and in the offline viewer. Keep the grader, answer files, pair map and examples out of the model context. These are public regression cases.

## Reproduce the recorded comparison

Run in this directory or the extracted kit with Python 3.9 or newer. No packages or API key are required.

```sh
python3 score.py runs/direct.csv
python3 score.py --facts runs/extracted.csv
```

Both return **1**. The first has two wrong field labels. The second drops two facts even though it matches every label. Exit **0** means all scored fields and, where supplied, all five source columns match the reference. Exit **2** indicates invalid input. Conversion commands exit 0 on a successful conversion without grading.

| Input | Exact pairs / 16 | Exact label rows / 32 | Labels / 128 | Row decisions / 32 | Unsafe approvals |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Review everything](runs/abstain.csv) | 0 | 6 | 29 | 10 | 0 |
| [Accept every populated field](runs/nonempty.csv) | 1 | 15 | 90 | 16 | 15 |
| [AI labels directly](runs/direct.csv) | 14 | 30 | 126 | 31 | 1 |
| [AI extracts, Claim Match checks](runs/extracted.csv) | 16 | 32 | 128 | 32 | 0 |

- **Q311**. The direct run approved a blank multipack attribute. For one intact factory unit, the worksheet requires `omit` to confirm deliberate omission. Blank means unknown.
- **Q680**. The direct run rejected a missing total instead of asking for review. Its row decision was still correct because the stated bottle size was wrong.
- **Q568 and Q817**. The extraction run lost 180 mL and 40 mL. Its five source columns match on **30/32 rows**, or **158/160 cells** including expected blanks. Of the 127 populated reference cells, 125 survived. Both cases still needed review because grouping was unknown.

## What the score counts

There are 16 [pairs](pairs.csv). All eight labels in a pair must match [the key](answers.csv) for one point. Fourteen pairs change at least one label. Two pairs keep the labels unchanged. Cases are shuffled, but identical drafts can reveal the pairing. Each case has four decisions for bottle count, volume per bottle, total volume and retailer grouping. A contradiction overrides a missing draft value at row level. An unsafe approval calls the whole row `ready` when the key says `reject` or `review`.

Use the header in [blank.csv](blank.csv) for labels or [the extraction instructions](extract.txt) for facts. Each ID must appear once. The grader accepts UTF-8 CSV up to 64 KiB. In the facts file, use positive integers of at most five digits for the three factors and fifteen for the stated total. Unknown values stay empty. Reference IDs in the [worksheet](reference.csv) are fictional. An unspecified group size remains unknown even if a total bottle count is given.

To inspect a run in the [bottle worksheet](https://shizhen-yi.github.io/shizhen-yi/field-checks/litre.html), save the first command's output to a **new** CSV and open it there. The second prints just the derived labels.

```sh
python3 score.py --facts runs/extracted.csv --worksheet
python3 score.py --facts runs/extracted.csv --labels
```

## Limits and provenance

The author-side trial used two separate Codex agent sessions with the same inherited model and case order, once per method. Both read the rules and task, then returned CSV without using a program to solve the cases. They had no prior conversation or answer files in their supplied context. The files were in a shared workspace, so isolation relied on restricted reading instructions. This was not a sealed exam. The exact model build and sampling settings were not independently recorded.

An AI author prepared the synthetic cases and specified the key separately from the checker. The cases, key, pairs, reference worksheet, prompts and primary measures were fixed locally before the runs. A third AI reader independently agreed with all 128 labels. There was no human panel. Source-cell agreement was added **after** inspecting both responses. The HTML and Python graders implement the same comparison. The fact checker uses the existing Claim Match rules. This small single-run comparison cannot separate prompt wording from model variation or establish general superiority. It measures neither human adoption nor approval by a marketplace.

The project and the kit use the repository's MIT license. Rebuild the viewer from the sources with `python3 build.py NEW_FILE.html`. The kit includes the unmodified Claim Match checker.

## 中文复核

[查看两次原始结果](https://shizhen-yi.github.io/shizhen-yi/field-checks/packing-test.html?lang=zh) · [下载离线包](https://shizhen-yi.github.io/shizhen-yi/field-checks/packing-test.zip)

Q568 的供货记录写明每瓶 180 毫升，厂家如何分组看不清。AI 提取时连容量也漏掉了。分组缺失本来就要整行待核，四项判断仍然全对。Q817 又漏了每瓶 40 毫升。只看最终结论，两次遗漏都看不出来。

选择“直接判断”或“提取资料”，把下载的英文题目单独交给新对话，再将完整 CSV 粘回评分页。两种方法各用一个新对话，不传答案或离线页。每对题的草稿相同，供货记录不同，八项判断全部相符才得一分。

直接判断答对 14 对，误放行一行。先提取再用规则核对答对 16 对，但只有 30 行提取完整。两种方法各跑了一次。检查资料是否完整是看过结果后追加的指标。两次输出都保留在 runs 文件夹。合成案例未做真人裁决，不能据此推断在真实店铺或其他模型上的效果。
