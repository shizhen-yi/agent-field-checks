---
name: signal-panel
description: Replay six Agent status slots and produce auditable recovery evidence
metadata:
  version: "1.0.1"
---

# Signal Panel

Run the examples from this Skill directory, the folder containing `SKILL.md`. For a project install, use `cd .agents/skills/signal-panel` from the project root. Resolve your own input paths before changing directories.

运行示例前，先进入本文件所在目录。使用自己的输入文件时，请先记下它的绝对路径。

Use this Skill to replay a small, six-slot Agent panel from an event log. It models heartbeats, timeouts, touch-read failures, reconnects, redraws, and expiring confirmations. Before every event, all slots are checked for an implicit heartbeat timeout; at the exact deadline the old connection and held action are stale. Every event is shown with an accepted flag, reason, and six-slot snapshot; the result includes the final state of `AG00` through `AG05`.

`recovery_required` means an interruption or failed touch read needs human review. `confirmation_expired` means a stale confirmation was rejected and was not automatically resent. `ready` means the replay had no interruption evidence. This is a Python-only simulation: it does not connect to hardware, send touches, or create real-world side effects.

中文说明：这是一个离线的小屏 Agent 状态回放器。每条事件前会检查所有槽位的隐式心跳超时，达到边界就取消旧按压；逐事件展示心跳、显式/隐式超时、触摸读取失败、重连取消按住动作、恢复重绘和过期确认拒绝，并给出六槽 snapshot 与最终证据。过期确认、断连后的旧 press_id 都不会自动重发或复用。工具不连接真实硬件，也不产生真实副作用。

```sh
python3 scripts/check.py examples/demo.json
```
