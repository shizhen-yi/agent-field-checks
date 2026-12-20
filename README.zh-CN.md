# Agent Field Checks

[English](README.md) · [切换 15 个示例](https://shizhen-yi.github.io/shizhen-yi/field-checks/?lang=zh) · [验收方法](docs/verification.md)

五个可以单独使用的 Agent Skill。每个都带一个离线 Python 检查器、三份虚构样例和可核对的结果。只需 Python 3.9 及以上版本的标准库。

**[16 对题全答对，怎么还漏了 180 毫升？](https://shizhen-yi.github.io/shizhen-yi/field-checks/packing-test.html?lang=zh)** AI 提取时漏掉两个单瓶容量，最终 128 个字段判断仍与参考相符。切换两次原始结果，或[用自己的模型复测](eval/packaging/README.md#中文复核)。

**[还要问供货方什么？](https://shizhen-yi.github.io/shizhen-yi/field-checks/litre.html?case=hold&lang=zh)** 每瓶 250 毫升，每个原装单元两瓶，店家合售几件却没写。点「保存追问清单」，把已填资料和问题一起交给同事，草稿里的猜测留在本地。[查看 24 道新题的提取对照](eval/retention/README.md)。

下载仓库后，在根目录运行这条命令，对照五种场景下的 15 个结论。

```sh
python3 tools/compare.py
```

[最后一条回复能改变试点决定吗？](https://shizhen-yi.github.io/shizhen-yi/field-checks/reply.html?lang=zh) 打开浏览器就能试。

[试着删掉片头配乐](https://shizhen-yi.github.io/shizhen-yi/field-checks/cues.html?lang=zh) · 追查片尾署名，保存可打印的核对页。

## 在 Codex 项目里试一个 Skill

准备好 Node.js、Git 和 Python 3.9+，在空项目中使用兼容 POSIX 的终端。第一条命令会联网下载创意去留并创建 `skills-lock.json`，同名 Skill 可能被覆盖。检查文件后再运行第二条。

```sh
DISABLE_TELEMETRY=1 DO_NOT_TRACK=1 npx skills@1.11.0 add shizhen-yi/agent-field-checks --skill idea-gate --agent codex --copy
python3 .agents/skills/idea-gate/scripts/check.py .agents/skills/idea-gate/examples/demo.json
```

查看 `decision`，这次应为 `stop`。将 `demo.json` 换成 `ready.json`，结果应为 `pilot`。[在线示例](https://shizhen-yi.github.io/shizhen-yi/field-checks/?lang=zh&case=idea-gate)提供每个场景对应的两条命令。这里已关闭 [Skills CLI](https://www.skills.sh/docs/cli) 的遥测。只用 Python 可以[直接解压 ZIP](#单独使用一个-skill)。

## 挑一个场景试试

**[恢复演练](skills/restore-drill/SKILL.md)** · [切换案例](https://shizhen-yi.github.io/shizhen-yi/field-checks/?lang=zh&case=restore-drill) · [输入格式](skills/restore-drill/format.md) · [ZIP](https://github.com/shizhen-yi/agent-field-checks/raw/refs/heads/main/packages/restore-drill.zip)

**清单里的文件全对，恢复后为什么还是导不出？** 两份文件字节一致，导出依赖的封面却没进清单。换到完整工作区，再对比存在版本冲突的工作区。工具只核对文件和声明的依赖，不执行恢复出来的项目。

在仓库根目录运行 `python3 skills/restore-drill/scripts/check.py --explain skills/restore-drill/examples/demo.json` 查找缺失的依赖。遇到格式问题，[详细提示](skills/restore-drill/format.md#定位第一处错误)能定位到 `manifest.files[0].size` 这样的具体字段。 三个 `*inventory.json` 文件是辅助清单。请将 `demo.json`、`ready.json` 或 `other.json` 作为检查器的输入。

**[商品卖点核对](skills/claim-match/SKILL.md)** · [切换案例](https://shizhen-yi.github.io/shizhen-yi/field-checks/?lang=zh&case=claim-match) · [输入格式](skills/claim-match/format.md) · [ZIP](https://github.com/shizhen-yi/agent-field-checks/raw/refs/heads/main/packages/claim-match.zip)

**同样是 450 毫升，哪一款真的带盖？** 敞口款可以保留容量卖点，带盖这句要删。画面里出现吸管和盒内附送吸管需要不同的人工标注。请先提取原子卖点，脚本按款型逐项比对，不读像素，也不判断译文。

**[450 升还是 450 毫升？](https://shizhen-yi.github.io/shizhen-yi/field-checks/?lang=zh&case=claim-match&mode=ready#capacity)** 编辑给每份标题填的容量字段都是 `450`。即便标题里写成了升，字段检查仍然会返回 `ready`。加上下面的参数，把标题里的容量和字段再对照一次。

```sh
python3 skills/claim-match/scripts/check.py --review-copy skills/claim-match/examples/capacity.json
```

查看 `wording_review`。中英文各三条，前两条写错了单位或多了负号，都提示 `manual_review`。第三条是 `surface_match`，表示容量字面一致，标题其余部分仍需人工确认。

[这版标题能上架吗？](https://shizhen-yi.github.io/shizhen-yi/field-checks/copy-review/zh.html) 三款水瓶，分别核对材质、部件和装箱单。选完标题可以下载拆好的字段，在本地重跑。

**同一货号，昨天带盖，今天还送吗？** [按套装、市场和日期查七条记录](skills/claim-match/format.md#one-offer-on-one-day)。请先确认每条来源已经批准。脚本无法核实审批状态，编号里写着“草稿”也会参与比对。保留 450 毫升，删掉“含杯盖”，挂带等两份装箱单核清后再写。

```sh
python3 skills/claim-match/scripts/offer.py skills/claim-match/examples/offer.json
```

示例退出码为 1。`evidence` 列出依据，`excluded` 说明其他记录为何不适用。

**五支笔配十个笔头、一个袋子。哪些卖点能写进共用标题？** [对照两份装箱单](skills/claim-match/format.md#shared-pack-counts)，按件和按包分开计算。

```sh
python3 skills/claim-match/scripts/pack.py skills/claim-match/examples/pack.json
```

前两条 `ready`，每支两个笔头，每包一个袋子。调色盘只在组合装里，共用标题应删掉这项，结果为 `reject`，退出码 1。

**[同样一升，谁把两瓶装在一起？](https://shizhen-yi.github.io/shizhen-yi/field-checks/litre.html?lang=zh)** 厂家双瓶装和店家搭售的两瓶都是一升，店家组合数却不同。试改六款商品，保存工作表，再离线复核。

```sh
python3 skills/claim-match/scripts/multipack.py --report skills/claim-match/examples/multipack.csv
```

示例退出码为 1。比较 `TWIN` 与 `PAIR`，两款都是两瓶各 500 毫升，只有店家组合的两瓶才填 2。[字段说明及适用范围](skills/claim-match/format.md#bottle-worksheet)。

### SKU Claim Review

[两款共用标题怎么写](docs/sku-review.md#中文) · 从每包 10 个替换笔头，算到每支笔配 2 个。附可复制的逐款核对步骤。

**照片里的第二节电池，能写进标题吗？**

[试着改一句商品文案](https://shizhen-yi.github.io/shizhen-yi/field-checks/copy-review/zh.html#sku-review)。F7 的说明卡只确认机内装有一节电池。照片里还有一节，装箱清单却拿不到。先保留能确认的部分，图注可以写“图中另有一节电池，是否随附待确认”。

我把这套逐句审稿流程贡献给了 [Agentic Awesome Skills v22.8.0](https://github.com/sickn33/agentic-awesome-skills/blob/v22.8.0/skills/sku-claim-review/SKILL.md)，名称是 **SKU Claim Review**。它接受草稿和来源文字。上面的 Claim Match 使用整理过的 JSON 字段，可以独立运行。两个工具分别安装。

在新建的空目录里，先把固定版本放进 `stage` 供检查。

```sh
gh skill install sickn33/agentic-awesome-skills skills/sku-claim-review --pin v22.8.0 --dir ./stage
```

读过 `stage/sku-claim-review/SKILL.md` 后，如需在新的 Git 项目中使用，执行下面的命令。在新 Codex 会话里输入 `$sku-claim-review`，贴入虚构练习。

```sh
gh skill install sickn33/agentic-awesome-skills skills/sku-claim-review --pin v22.8.0 --agent codex --scope project
```

我在 macOS arm64 上用 GitHub CLI 2.108.0 验过这两条命令。仓库很大，只按技能名搜索和路径预览都失败了。[查看复测记录](https://github.com/cli/cli/issues/15351#issuecomment-7872802853)

**[换镜与署名](skills/cut-credits/SKILL.md)** · [切换案例](https://shizhen-yi.github.io/shizhen-yi/field-checks/?lang=zh&case=cut-credits) · [输入格式](skills/cut-credits/format.md) · [ZIP](https://github.com/shizhen-yi/agent-field-checks/raw/refs/heads/main/packages/cut-credits.zip)

**片头删了配乐，片尾还要给作曲人署名吗？** 片尾仍在用同一首曲子。试试[三份剪辑记录](https://shizhen-yi.github.io/shizhen-yi/field-checks/cues.html?lang=zh)，先找出勾选了复核却没写来源的照片，再看最后一处音乐引用消失时谁能从名单上撤下。

```sh
python3 skills/cut-credits/scripts/check.py --explain skills/cut-credits/examples/cue-hold.json
python3 skills/cut-credits/scripts/check.py --review-zh skills/cut-credits/examples/cue-keep.json > review-zh.html
python3 skills/cut-credits/scripts/check.py --credits skills/cut-credits/examples/cue-keep.json
```

第二条命令请写到新文件。核对页可打印。第三条输出可粘贴的署名草稿。来源待核时，文字模式会暂停，不输出残缺名单。

**[创意去留](skills/idea-gate/SKILL.md)** · [切换案例](https://shizhen-yi.github.io/shizhen-yi/field-checks/?lang=zh&case=idea-gate) · [输入格式](skills/idea-gate/format.md) · [ZIP](https://github.com/shizhen-yi/agent-field-checks/raw/refs/heads/main/packages/idea-gate.zip)

**四个人都说喜欢，最后一条回复能改变决定吗？** 两人用过，一人没用，还有一人没回。试点要求使用率至少达到 60%。[试试两种回答](https://shizhen-yi.github.io/shizhen-yi/field-checks/reply.html?lang=zh)。

```sh
python3 skills/idea-gate/scripts/check.py --explain skills/idea-gate/examples/reply-pending.json
```

查看 `explanation.if_all_reply`。当前分母是结果明确的三人，使用率为 2/3。若最后一人确认没用，使用率就降为 2/4，小范围试点变成停止。换成 `reply-yes.json` 或 `reply-no.json` 即可核对。

**[端侧状态回放](skills/signal-panel/SKILL.md)** · [切换案例](https://shizhen-yi.github.io/shizhen-yi/field-checks/?lang=zh&case=signal-panel) · [输入格式](skills/signal-panel/format.md) · [ZIP](https://github.com/shizhen-yi/agent-field-checks/raw/refs/heads/main/packages/signal-panel.zip)

**连接恢复了，断线前按下的确认还有效吗？** 逐步回放六个状态位，观察触摸读取失败和连接变化如何影响确认。这里是独立的软件模拟，未连接开发板、固件或无线电，也不会指挥真实的 Agent。

## 单独使用一个 Skill

[下载带校验清单的发布版](https://github.com/shizhen-yi/agent-field-checks/releases/latest) · [本地体验反馈](https://shizhen-yi.github.io/shizhen-yi/feedback/?project=agent-field-checks&lang=zh)

下载一个 ZIP，按[校验清单](packages/SHA256SUMS.txt)核对 SHA-256。解压到以该 Skill 命名的空文件夹，确保顶层能看到 `SKILL.md`。可直接阅读操作说明，也可让兼容的宿主载入该目录。不同宿主的发现方式可能不同。

在解压目录运行 `python3 scripts/check.py examples/demo.json`，把文件名换成 `ready.json` 或 `other.json` 可对照另外两种结果。退出码为零只表示输入有效，采取行动前要看 `decision`。[查看全部输出](docs/results.json)。仅使用可信本地路径。示例均为虚构。

## 从仓库根目录复测

```sh
python3 -m unittest discover -s tests -v
python3 tools/verify.py
```

验证器逐文件比较源码和压缩包，再分别从两处运行每个样例，与留存的结果对照。[MIT](LICENSE)
