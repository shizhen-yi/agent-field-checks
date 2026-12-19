# Signal Panel format

The JSON input has exactly `slots`, `events`, and positive integer-millisecond `timeout_ms`. `slots` must be the ordered six IDs `AG00`–`AG05`, each with a custom label. Events are chronological and have strictly increasing positive integer `seq` and nondecreasing integer-millisecond `at` values. Duplicate JSON keys and non-finite numbers are rejected. Supported events are `heartbeat`, `heartbeat_timeout`, `touch_read` (`ok`), `press_start` (`press_id`, `expires_at`), `reconnect`, `redraw`, and `confirm` (`press_id`).

输出是 JSON：顶层 `decision` 为 `ready`、`recovery_required` 或 `confirmation_expired`；`events` 保存逐事件证据，每条含当时六槽 `snapshot`，其形状与 `final` 一致；`final` 保存六槽最终状态，`evidence` 说明中断、过期确认、无自动重发和纯模拟边界。每条事件开始前会对所有槽位隐式检查心跳超时，时间达到（`>= timeout_ms`）就使连接和旧按压失效；显式 timeout 仍保留。确认时间达到 `expires_at` 也拒绝，断连/重新握手会清除旧动作，旧 press_id 不能复用。任何被拒操作都不会返回 `ready`。

The checker never inspects a device, sends a command, or claims a hardware result. It only replays the supplied synthetic log.

Each slot consumes a `press_id` on the first attempt. Confirmation requires a live matching hold strictly before expiry. Redrawing only records an update. A reconnect clears the old hold and starts a new heartbeat window. An interrupted trace remains flagged even when the last snapshot looks healthy. The ready decision covers the events in this trace only. It does not require six active agents.
