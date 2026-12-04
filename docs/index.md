# ChatEvent

ChatEvent 捕获已授权社区与外部系统的动作，统一保存为不可变序号事件，并通过网页、命令行、流式接口展示、过滤与触发跨框架对话。**采集配置决定抓什么，保存视图决定看什么，触发规则决定何时唤醒哪个 Agent 框架。**

```text
平台 Webhook / 事件队列 / emit / 受控 Producer → ChatEvent (SQLite) → 查询 / SSE / 多框架 Trigger 唤醒
```

<div class="grid cards" markdown>

- **接入社区**

    配置 Zulip 官方事件队列、Discourse 签名 webhook 或只读主题回填。

    [注册采集范围](monitoring.md) · [动作覆盖](platform-actions.md)

- **筛选需要的信息**

    组合来源、动作、作者、目标、标签和时间条件；先筛选，再分页，保存为可复用视图。

    [过滤与视图](filtering.md)

- **让工具和 Agent 读取或被动唤醒**

    支持按稳定序号游标增量拉取、SSE 订阅，或通过受签名的 Trigger 唤醒 Hermes、Codex、Antigravity、Claude Code、Gemini CLI 与 Webhook。

    [事件触发](triggers.md) · [快速开始](quickstart.md) · [接口参考](reference.md)

- **查看完整能力**

    真实命令树、接口树与实现状态，避免把平台目录误认为已接通能力。

    [CLI 树](cli-tree.md) · [接口树](interface-tree.md) · [发行说明](changelog.md)

</div>

## 运行与边界

默认数据库位于 ChatEnv 的 `<chatarch-home>/chatevent/events.db`；兼容 `$CHATARCH_HOME/chatevent/events.db` 与 `~/.chatarch/chatevent/events.db`。使用 `chatevent paths --json` 回读实际位置，使用 `chatevent --tree` 查看真实命令。

保存 `Subscription` 不等于采集器已运行；附带脚本的 `Producer` 默认处于 `pending_approval`，必须通过人工 `SHA256` 审批锁定后才会调度；唤醒回调采用 `0600` 共享密钥做 `HMAC-SHA256` 签名与防重放校验。平台目录的 `capture_status` 区分已实现与仅目录动作。采集只覆盖当前凭据可见的数据，查询过滤不能扩大权限。Voice 始终只保留元数据。
