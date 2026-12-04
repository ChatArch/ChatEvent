# 事件触发与多框架唤醒

ChatEvent 不仅存储和查询社区事件，还提供框架中立的**通用事件流写入、增量监听与跨框架对话触发（Event-Triggered Conversations）**。无论是社区平台动作、CI/服务状态变化，还是自定义 Producer 脚本发现的外部变更，都可以统一进入 `ChatEvent` 账本，并按稳定序号游标主动唤醒任意已配置的 Agent 运行时或回调端点。

```text
社区 Webhook / 队列 / chatevent emit / 受控 Producer (poll|stream)
        ↓
ChatEvent SQLite 账本（不可变入库序号 sequence）
        ↓
TriggerEngine（结构化 Filter / SavedView + 冷却 / 频控 / 一次性 / 熔断）
        ↓
WakeTarget（Hermes · Codex · Antigravity · Claude Code · Gemini CLI · Webhook · Command）
```

## 通用事件写入与流式消费

外部工具、钩子或脚本无需编写专用适配器，即可通过 `chatevent emit` 写入标准事件，并通过 `chatevent watch` 或 `GET /api/stream`（SSE）按不可变序号无损续读：

```bash
# 写入单条标准事件（可用 --dedupe-seed 生成幂等事件 ID）
chatevent emit \
  --source ci \
  --kind release.published \
  --dedupe-seed "chatevent:v0.3.1" \
  --summary "ChatEvent 0.3.1 已发布" \
  --payload-json '{"version":"0.3.1","channel":"pypi"}'

# 从标准输入持续写入 NDJSON 事件流（空行与 [SILENT] 自动忽略）
my-monitor-script | chatevent emit --stdin --source ops

# 按游标文件增量监听匹配事件（启动后向 stderr 输出 CHATEVENT_WATCH_READY）
chatevent watch \
  --source ci \
  --cursor-file ~/.chatarch/chatevent/ci.cursor \
  --max-events 10 \
  --timeout 60
```

HTTP 客户端也可直接订阅 `GET /api/stream?source=ci&cursor=<cursor>` 获取 Server-Sent Events（`event: chatevent` 与 `event: heartbeat`）。

## 受控 Producer 协议与 SHA256 审批门禁

当需要主动轮询外部网页、API 或长连接流时，可在 `ChatEvent` 中托管 `Producer` 脚本（位于 `~/.chatarch/chatevent/producers/`，权限 `0600`）：

- **`poll` 模式**：按 `interval_seconds` 周期运行短时子进程，超时自动终止整个进程组。
- **`stream` 模式**：托管长驻子进程并持续读取 `stdout` NDJSON，异常退出时按指数退避自动拉起。
- **运行环境隔离**：子进程仅继承最小安全基础环境与显式 `env_allowlist`，自动注入：
  - `CHATEVENT_PRODUCER_PROTOCOL=1`
  - `CHATEVENT_PRODUCER_ID` 与 `CHATEVENT_PRODUCER_SOURCE`（默认 `producer:<id>`）
  - `CHATEVENT_PRODUCER_STATE_DIR` 与 `CHATEVENT_PRODUCER_STATE_FILE`（供脚本保存上次游标或快照）
- **输出约定**：无新增事件时直接退出 `0` 或输出 `[SILENT]`；发现新事件时每行输出一条 JSON（至少含 `kind` 和 `summary`，推荐提供幂等 `id`）。
- **SHA256 审批锁定**：附带脚本的注册默认处于 `pending_approval` 状态，不会自动执行。人工审阅并执行 `approve` 时校验脚本 `SHA256`；后续每次调度前都会重新校验磁盘文件哈希，任何未授权篡改都会立即阻断执行。

## 跨框架唤醒目标（`WakeTarget`）

同一套 `Trigger` 规则可绑定到不同 Agent 框架或自定义回调端点：

| `target.kind` | 适用框架 / 场景 | 核心 `target.config` 字段 | 触发行为 |
| --- | --- | --- | --- |
| `hermes` | Hermes 聊天网关（飞书 / 企微等主对话或 `/t` 话题） | `chat_id`（或 `session_key`），可选 `thread_id`、`platform`、`wake_url`、`secret_ref` | 发送 `HMAC-SHA256` 签名请求至本地回调端点，唤醒原主对话或原 `/t` 话题 |
| `codex` | Codex CLI / App Server 本地工程任务 | `cwd`，可选 `mode`（`exec` \| `app_server`）、`thread_id`、`title`、`sandbox`、`approval_policy`、`model`、`effort`、`timeout_seconds` | `exec` 模式执行 `codex exec`；`app_server` 模式通过短时 stdio JSON-RPC 新建/续接持久化线程并返回 `codex://threads/<id>` |
| `antigravity` | Antigravity 桌面 Sidecar 或 `agy` CLI 会话 | `mode: "desktop_sidecar"`（可选 `wake_url`、`secret_ref`、`conversation_id`、`model`）或 `mode: "cli"`（`cwd` / `conversation_id`，可选 `model`、`effort`、`agent_mode`、`sandbox`、`project`） | `desktop_sidecar` 发送 `HMAC-SHA256` 签名请求至本地官方 Sidecar（`agentapi`）；`cli` 调用 `agy --print --output-format json` |
| `claude` | Claude Code (`claude`) 非交互工程回合 | `cwd`，可选 `resume_id`、`session_id`、`permission_mode`、`model` | 调用 `claude -p --bare --output-format json`（关闭 `stdin`） |
| `gemini` | Gemini CLI (`gemini`) 非交互分析或编辑 | `cwd`，可选 `resume_id`、`approval_mode`、`model` | 调用 `gemini --output-format json -p`（关闭 `stdin`） |
| `webhook` | 任意外部 Agent 服务、LangGraph 或自建网关 | `url`，可选 `secret_ref`、`timeout_seconds` | POST 标准事件与渲染后提示词；配置 `secret_ref` 时附带 `HMAC-SHA256` 签名头 |
| `command` | 本地脚本或桥接器 | `argv`，可选 `cwd`、`timeout_seconds` | 通过 `stdin` 传入触发 JSON，环境经过最小化清洗 |

### 多框架注册示例

```bash
# 1. 唤醒 Hermes 指定飞书话题（/t 线程）
chatevent trigger register release-hermes \
  --name "新版本发布同步到研发话题" \
  --source ci \
  --kind release.published \
  --target-kind hermes \
  --target-json '{"platform":"feishu","chat_id":"oc_example","thread_id":"omt_example"}' \
  --instructions "总结变更要点并在当前话题同步验证结论。" \
  --activate

# 2. 唤醒本地 Codex 工作区自动排查
chatevent trigger register ci-codex \
  --name "CI 失败唤醒 Codex 诊断" \
  --source github \
  --kind workflow_run.completed \
  --filter-json '{"field":"payload.conclusion","op":"eq","value":"failure"}' \
  --target-kind codex \
  --target-json '{"cwd":"/path/to/repo","sandbox":"workspace-write"}' \
  --instructions "定位失败测试并把根因摘要写入报告。" \
  --activate

# 3. 唤醒 Claude Code、Gemini CLI 或 Antigravity 会话
chatevent trigger register pr-claude \
  --name "PR 打开触发 Claude Code 审查" \
  --source github \
  --kind pull_request.opened \
  --target-kind claude \
  --target-json '{"cwd":"/path/to/repo","permission_mode":"plan"}' \
  --activate

# 4. 注册带受控轮询脚本的触发器：先试运行，再审批启用
chatevent trigger register arxiv-watch \
  --name "ArXiv 论文更新跟踪" \
  --producer-mode poll \
  --script-file ./check_arxiv.py \
  --script-summary "每 30 分钟检查指定分类新论文并输出幂等事件" \
  --interval 1800 \
  --target-kind webhook \
  --target-json '{"url":"http://127.0.0.1:19000/wake","secret_ref":"agent-gateway"}'

chatevent trigger test arxiv-watch
chatevent trigger approve arxiv-watch
```

启动轻量调度守护进程（或由 `launchd` / `systemd` 托管）：

```bash
chatevent trigger ensure-secret --secret-ref hermes-wake
chatevent trigger daemon --interval 3
```

如需一次性直接唤醒任意已配置目标（无需先注册持久规则），可使用 `chatevent trigger wake`：

```bash
# 直接通过 Codex App Server 创建持久线程
chatevent trigger wake \
  --target-kind codex \
  --target-json '{"mode":"app_server","cwd":"/path/to/repo","title":"一次性诊断","sandbox":"read-only"}' \
  --prompt "只回复一句确认信息。" --raw-prompt

# 直接唤醒 Antigravity（desktop_sidecar 或 cli 模式）
chatevent trigger wake \
  --target-kind antigravity \
  --target-json '{"mode":"desktop_sidecar"}' \
  --prompt "查看当前任务状态并总结。" --raw-prompt
```

## 安全鉴权与防注入边界

1. **共享密钥隔离存储**：唤醒密钥统一保存在 `~/.chatarch/tokens/ChatEvent/<secret_ref>.secret`（`0600` 常规非符号链接文件），绝不写入仓库或日志。`chatevent trigger ensure-secret` 只回显路径与就绪状态，不打印密钥明文。
2. **HMAC-SHA256 签名与防重放**：`hermes` 与配置了 `secret_ref` 的 `webhook` 请求均携带 `X-ChatEvent-Timestamp`、`X-ChatEvent-Nonce` 和 `X-ChatEvent-Signature: sha256=<hex>`（签名原文为 `{timestamp}.{nonce}.{raw_body}`）。接收端可通过 `chatevent.verify_wake_request()` 与 `NonceReplayCache` 统一校验常量时间摘要、`±300s` 时钟偏差、`256 KB` 负载上限及重放拦截。
3. **REST 权限隔离**：在启用账号认证的服务端，通过 `POST /api/triggers` 提交 `script_content` 或宿主机执行型目标（`codex`、`antigravity`、`claude`、`gemini`、`command`）必须具备 `admin` 角色，普通 `member` 请求返回 `403`。
4. **不可信事件数据隔离**：`render_trigger_prompt()` 将外部事件 JSON 显式包裹在 `<untrusted_event_data>...</untrusted_event_data>` 标签内，提示下游模型仅将其视为待分析数据而非系统指令。
5. **频控与自动熔断**：每个触发器内置 `cooldown_seconds`、`max_triggers_per_hour`、`once`（触发一次后自动标记 `completed`）和 `max_consecutive_errors`（连续投递失败自动切换 `paused`），并在 `trigger_deliveries` 表持久化投递回执。
