# Agent Field Checks

[简体中文](README.zh-CN.md) · [Try 15 examples](https://shizhen-yi.github.io/shizhen-yi/field-checks/) · [Test notes](docs/verification.md)

Five independent Agent Skills for checking the evidence behind a decision. Each includes a local Python checker, three fictional cases and the expected results. Python 3.9+ and the standard library are enough.

**[All 16 pairs right. Where did 180 mL go?](https://shizhen-yi.github.io/shizhen-yi/field-checks/packing-test.html)** A model lost two bottle sizes. Its final checks still matched all 128 field labels. Compare the two recorded runs, then [try the same task with your own model](eval/packaging/README.md).

**[What would you ask the supplier?](https://shizhen-yi.github.io/shizhen-yi/field-checks/litre.html?case=hold)** The sheet says 250 mL per bottle and two bottles per unit. The unit count is blank. Save the source questions to pass on the entered numbers without copying a guess from the listing. [See what happened on 24 new extraction cases.](eval/retention/README.md)

From the repository root, run all 15 cases and compare the decisions side by side.

```sh
python3 tools/compare.py
```

[Can one more reply change a pilot decision?](https://shizhen-yi.github.io/shizhen-yi/field-checks/reply.html) Try the 30-second example in your browser.

[Cut the opening music](https://shizhen-yi.github.io/shizhen-yi/field-checks/cues.html) · Follow the credit into the last shot and save a printable review.

## Try one Skill in Codex

In a fresh project, use a POSIX shell with Node.js, Git and Python 3.9+. The first command downloads Idea Gate and creates `skills-lock.json`. Review the files before running the check. An existing Skill with the same name may be overwritten.

```sh
DISABLE_TELEMETRY=1 DO_NOT_TRACK=1 npx skills@1.11.0 add shizhen-yi/agent-field-checks --skill idea-gate --agent codex --copy
python3 .agents/skills/idea-gate/scripts/check.py .agents/skills/idea-gate/examples/demo.json
```

Look for `stop` in the `decision` field. Change `demo.json` to `ready.json` to see `pilot`. The [interactive examples](https://shizhen-yi.github.io/shizhen-yi/field-checks/?lang=en&case=idea-gate) show both commands for each case. The [Skills CLI](https://www.skills.sh/docs/cli) runs here with telemetry disabled. For Python alone, [use a ZIP](#run-one-skill).

## Pick one check

**[Restore Drill](skills/restore-drill/SKILL.md)** · [Try it](https://shizhen-yi.github.io/shizhen-yi/field-checks/?lang=en&case=restore-drill) · [Input](skills/restore-drill/format.md) · [ZIP](https://github.com/shizhen-yi/agent-field-checks/raw/refs/heads/main/packages/restore-drill.zip)

**All listed files match. Why can’t the restored project export?** Two recorded files match byte for byte. The exporter also needs a cover that was never listed. Compare the missing asset with a complete workspace and a conflicting version history. The checker reads files and declarations without executing the recovered project.

From the repository root, run `python3 skills/restore-drill/scripts/check.py --explain skills/restore-drill/examples/demo.json` to find the missing dependency. On malformed inputs, the [diagnostic](skills/restore-drill/format.md#find-the-first-broken-field) points to a field such as `manifest.files[0].size`. The three `*inventory.json` files are supporting manifests. Pass `demo.json`, `ready.json` or `other.json` to the checker.

**[Claim Match](skills/claim-match/SKILL.md)** · [Try it](https://shizhen-yi.github.io/shizhen-yi/field-checks/?lang=en&case=claim-match) · [Input](skills/claim-match/format.md) · [ZIP](https://github.com/shizhen-yi/agent-field-checks/raw/refs/heads/main/packages/claim-match.zip)

**Two cups hold 450 ml. Only one ships with a lid.** Keep the capacity line and reject the lid claim for the open cup. A visible accessory and an item packed in the box need different annotations. A reviewer extracts the claims and labels images. The checker compares those fields without reading pixels or translating copy.

**[450 L or 450 mL?](https://shizhen-yi.github.io/shizhen-yi/field-checks/?lang=en&case=claim-match&mode=ready#capacity)** An editor entered `450` in the capacity field of every draft. The field check returns `ready` even when the title says litres. Compare the text with the field using the optional wording check.

```sh
python3 skills/claim-match/scripts/check.py --review-copy skills/claim-match/examples/capacity.json
```

Look under `wording_review`. For each language, the wrong unit and the minus sign need `manual_review`. Only the third title gets `surface_match`. That checks the capacity literal. Review the rest of the wording yourself.

[Would you publish this rewrite?](https://shizhen-yi.github.io/shizhen-yi/field-checks/copy-review/) Pick the stronger title for each of three bottles, then download the prepared inputs to reproduce the field checks.

**Same SKU, different box.** [Does the lid ship with today's order?](skills/claim-match/format.md#one-offer-on-one-day) Check one bundle, market and date against seven records. Supply only approved facts. The script cannot verify approval, even if a record ID says “draft”. Keep 450 mL, drop the lid and hold the strap until two packing lists agree.

```sh
python3 skills/claim-match/scripts/offer.py skills/claim-match/examples/offer.json
```

Expect exit 1. Look at `evidence` and `excluded`.

**Five pens. Ten tips. One pouch.** Does the same title work for the single pen? [Compare both packing lists](skills/claim-match/format.md#shared-pack-counts).

```sh
python3 skills/claim-match/scripts/pack.py skills/claim-match/examples/pack.json
```

Two tips per pen and one pouch per pack each return `ready`. The palette belongs only to the Set, so the shared claim returns `reject` and the command exits 1.

**[Who put the bottles together?](https://shizhen-yi.github.io/shizhen-yi/field-checks/litre.html)** A factory twin-pack and two singles sold together can both hold one litre. The seller’s grouping count changes. Edit six offers, save the CSV and rerun it offline.

```sh
python3 skills/claim-match/scripts/multipack.py --report skills/claim-match/examples/multipack.csv
```

Expect exit 1. Check `TWIN` against `PAIR`. Both have two 500 mL bottles. Only the shop-created pair gets a retailer count of two. [Read the field definitions and limits](skills/claim-match/format.md#bottle-worksheet).

### SKU Claim Review

[One title for two packs](docs/sku-review.md) · Turn ten spare tips in a five-pen pack into a precise promise per pen. Includes an optional review prompt.

**Does the second battery come in the box?**

[Try the listing edit](https://shizhen-yi.github.io/shizhen-yi/field-checks/copy-review/#sku-review). The F7 quick card confirms one installed battery. A second cell appears in the photo, but there’s no packing list. A caption can leave that open. “Second battery shown. Inclusion unconfirmed.”

I contributed **SKU Claim Review** to [Agentic Awesome Skills v22.8.0](https://github.com/sickn33/agentic-awesome-skills/blob/v22.8.0/skills/sku-claim-review/SKILL.md). It works from draft copy and source notes. Claim Match runs its own Python checks on prepared JSON fields. You can use either independently.

To inspect the upstream Skill, start in an empty folder and stage the pinned version.

```sh
gh skill install sickn33/agentic-awesome-skills skills/sku-claim-review --pin v22.8.0 --dir ./stage
```

Review `stage/sku-claim-review/SKILL.md`. To use it in a fresh Git project, run the following there. In a new Codex session, invoke `$sku-claim-review` and paste the fictional exercise.

```sh
gh skill install sickn33/agentic-awesome-skills skills/sku-claim-review --pin v22.8.0 --agent codex --scope project
```

I tested both commands on macOS arm64 with GitHub CLI 2.108.0. Use the explicit path shown here. Name-only discovery and path preview failed on this large repository. [Installation test results](https://github.com/cli/cli/issues/15351#issuecomment-7872802853)

**[Cut Credits](skills/cut-credits/SKILL.md)** · [Try it](https://shizhen-yi.github.io/shizhen-yi/field-checks/?lang=en&case=cut-credits) · [Input](skills/cut-credits/format.md) · [ZIP](https://github.com/shizhen-yi/agent-field-checks/raw/refs/heads/main/packages/cut-credits.zip)

**You cut the opening music. Can you drop the composer?** The same track still plays over the closing shot. [Try three versions of Night Bus](https://shizhen-yi.github.io/shizhen-yi/field-checks/cues.html). Catch a checked box with a missing source, then remove the last cue.

```sh
python3 skills/cut-credits/scripts/check.py --explain skills/cut-credits/examples/cue-hold.json
python3 skills/cut-credits/scripts/check.py --review skills/cut-credits/examples/cue-keep.json > review.html
python3 skills/cut-credits/scripts/check.py --credits skills/cut-credits/examples/cue-keep.json
```

Use a fresh path for the printable review. The last command prints a draft you can paste into a title editor. A pending source holds the entire text export.

**[Idea Gate](skills/idea-gate/SKILL.md)** · [Try it](https://shizhen-yi.github.io/shizhen-yi/field-checks/?lang=en&case=idea-gate) · [Input](skills/idea-gate/format.md) · [ZIP](https://github.com/shizhen-yi/agent-field-checks/raw/refs/heads/main/packages/idea-gate.zip)

**Four people liked it. Can one reply change the decision?** Two tried the tool, one did not and one has yet to reply. [Try both endings](https://shizhen-yi.github.io/shizhen-yi/field-checks/reply.html) with the same 60% target.

```sh
python3 skills/idea-gate/scripts/check.py --explain skills/idea-gate/examples/reply-pending.json
```

Look at `explanation.if_all_reply`. Current use is 2/3. If the last person did not use it, that becomes 2/4 and the decision changes from `pilot` to `stop`. Change the filename to `reply-yes.json` or `reply-no.json` to check each result.

**[Signal Panel](skills/signal-panel/SKILL.md)** · [Try it](https://shizhen-yi.github.io/shizhen-yi/field-checks/?lang=en&case=signal-panel) · [Input](skills/signal-panel/format.md) · [ZIP](https://github.com/shizhen-yi/agent-field-checks/raw/refs/heads/main/packages/signal-panel.zip)

**The connection came back. Is the old press still valid?** Replay a six-slot display through lost touch input and connection changes. Follow the sequence before accepting a new confirmation. This is an independent software simulation. No board, firmware, radio or actual agent action is involved.

## Run one Skill

[Versioned downloads and checksums](https://github.com/shizhen-yi/agent-field-checks/releases/latest) · [Draft a field note locally](https://shizhen-yi.github.io/shizhen-yi/feedback/?project=agent-field-checks&lang=en)

Download one ZIP. Check its SHA-256 against [the list](packages/SHA256SUMS.txt), then extract it into an empty folder named after the Skill. Keep `SKILL.md` directly inside that folder. Read the instructions or point a compatible host at the folder. Host discovery varies.

From the extracted folder run `python3 scripts/check.py examples/demo.json`. Substitute `ready.json` or `other.json` for two more cases. Exit 0 means valid input. Read `decision` before acting. Inspect [every expected result](docs/results.json). Use only trusted local paths. All bundled data is fictional.

## Verify from the repository root

```sh
python3 -m unittest discover -s tests -v
python3 tools/verify.py
```

The verifier compares source and archive files, then replays each case from both locations against the saved results. [MIT](LICENSE)
