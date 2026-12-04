# 更新日志

## 0.3.1 - 2026-12-04

- 新增通用事件流写入与消费：`chatevent emit`（支持单条幂等写入与 `--stdin` NDJSON 流）、`chatevent watch`（支持本地 SQLite 与远程 API 的单调序号游标续读）以及 `GET /api/stream`（SSE）。
- 新增框架中立的受控 Producer 与多框架 Trigger 引擎（`chatevent trigger *` 与 `/api/triggers*`）：托管 `poll`/`stream` 两类脚本 Producer，强制 `pending_approval` 状态与 `SHA256` 完整性审批门禁。
- 支持跨框架唤醒目标（`WakeTargetSpec`）：原生覆盖 `hermes`、`codex`、`antigravity`、`claude`、`gemini`、`webhook` 与 `command`，内置冷却、小时频控、一次性触发与连续错误自动熔断，并记录 `trigger_deliveries` 持久化回执。
- 新增唤醒安全签名与防重放校验：`~/.chatarch/tokens/ChatEvent/` 下的 `0600` 共享密钥管理、`HMAC-SHA256`（`X-ChatEvent-Timestamp` / `X-ChatEvent-Nonce` / `X-ChatEvent-Signature`）、`NonceReplayCache`、REST 宿主机目标 `admin` 角色隔离以及 `<untrusted_event_data>` 提示词注入边界。
- 补齐双语[事件触发文档](docs/triggers.md)、CLI 树、接口树与社区可选调度伴侣说明。

## 0.3.0 - 2026-10-20

- 新增有界结构化条件、服务端过滤、按不可变入库序号分页与 owner 视图 CRUD；保留旧读接口但不再把 `next_since` 描述为无损 checkpoint。
- Zulip 官方队列扩展为多动作分发、批量消息变更展开和覆盖计数；Discourse webhook 按上游事件名解析多类动作并验证可配置原始体 HMAC；新增只读 topic/posts 快照回填。
- 事件读取与写入收紧账号权限，网页与 CLI 共用查询语义。
- 捕获目录区分已实现和仅目录动作；修复有界队列空闲轮询、失败清理、批量变更范围匹配和视图排序。
- 固定历史事件归属，保留订阅身份绑定，按 owner 隔离存储去重；删除或复用配置不转移历史访问权。

## 0.2.5 - 2026-09-11

- Web 登录接入 ChatLogin 共享核心：账号密码校验保留 EventStore 用户、角色、启用状态和既有 PBKDF2 字符串格式，密码哈希/校验委托 ChatLogin，启动迁移不会重写已有用户密码。
- 浏览器 session 改用 ChatLogin `SessionManager` + `MemorySessionStore`，支持 TTL、容量上限、登录轮换和登出撤销；每个受保护请求仍从 EventStore 回查当前用户启用状态和角色。
- Cookie 认证的用户、token、订阅写操作现在要求 `X-CSRF-Token`；验证成功的 `arch_xxx` API token 和 legacy bootstrap admin token 继续免 CSRF，伪造 token header 不会绕过 cookie CSRF。
- 默认登录页改为 ChatLogin `LoginUI` 与其公共 assets，保留 `/api/login`、`/api/session` 的兼容响应字段，并为 dashboard/CLI username-password 模式补齐 CSRF。

## 0.2.4 - 2026-08-26

- 新增 temporary Zulip topic watch：可用普通 `Subscription` 记录短期监听指定 stream/topic，metadata 包含 `temporary`、`assignment_id`、`interval_seconds`、`expires_at`、`hot_until`、`content_policy` 和 policy boundary。
- 新增 `capture watch-zulip-topic` 与 `capture subscription-once`，支持为保存的 Zulip topic subscription 执行一次 bounded poll，并用 Zulip message id 推进 durable cursor。
- Zulip normalizer 补充 sender identity 字段和 actor metadata，便于消费端执行特定用户/demo/bot/self 过滤；ChatEvent 仍只负责平台 scope capture，不嵌入 assignment policy。
- Reference/monitoring/CLI tree 文档与 focused Zulip watch、adapter、CLI 测试同步覆盖临时 watch contract。

## 0.2.3 - 2026-08-26

- 新增 Speakr/ChatVoice metadata capture：注册 `source=voice`，支持 `talk.created` / `talk.updated` action，以及 `capture voice-backfill` / `capture voice-once`。
- Voice capture 只读取 ChatVoice list metadata endpoint，payload 保留 talk ID、标题、tags、时间、时长和摘要/转写可用性布尔值，不保存 summary/transcript/preview 正文或 token。
- Voice incremental capture 显式比较上一条已存事件的 tag snapshot；即使 ChatVoice 的 `updated_at` 没变化，tag 变化也会生成 `talk.updated`，并通过 metadata fingerprint 防止被旧 dedupe key 吞掉。

## 0.2.2 - 2026-08-22

- 新增 X/Twitter 平台目录：`source=x`，支持 `post.created` action，并区分当前网页 URL 获取路径 `x-web-url`。
- 新增 `capture x-user` 与 `capture x-status`，可通过公开 X 用户页 / status URL 捕获 post 并写入 Event 历史。
- X normalizer 记录作者、正文、原始 URL、发布时间、target chain、raw payload 和 acquisition metadata；重复轮询会走现有 dedupe/seen_count。
- README、CLI tree、平台 action 文档和测试同步覆盖 X 支持。

## 0.2.1 - 2026-08-21

- 补齐标准 ChatStyle brief tree 入口：新增 `chatevent --tree-brief`，保留命令节点和说明但省略参数签名。
- 同步 CLI tree 文档、README、reference 和测试，确保 `--tree` / `--tree-brief` 都是可验收入口。

## 0.2.0 - 2026-08-19

- 对齐标准 Chat 系列包规范：新增 `click`、`chatstyle`、`chatenv` 依赖。
- `chatevent --tree` 改为由 ChatStyle 渲染的标准 CLI 树，保留现有 argparse 执行路径，避免破坏已发布命令行为。
- 新增 `chatevent.config:ChatEventConfig` 并注册到 ChatEnv `chatenv.configs` entry point；ChatEvent 运行态/API/登录 bootstrap ENV 交给 ChatEnv profile/secret 管理。
- 默认 ChatArch home 解析优先使用 ChatEnv `get_paths().home_dir`，同时保留 `CHATARCH_HOME`、`CHATEVENT_DB` 和旧路径迁移兼容。
- MkDocs 导航改为标准分组，新增 `CLI 树` 与 `接口树` 中英文页面，并同步 README/reference 的接口说明。

## 0.1.5 - 2026-08-19

- 修正登录模型：Web 主页改为账号密码登录，`arch_xxx` token 不再作为网页登录凭据。
- 新增 password hash 存储与 bootstrap 管理员账号初始化：`CHATEVENT_BOOTSTRAP_USERNAME` + `CHATEVENT_BOOTSTRAP_PASSWORD_FILE`。
- 新增 API Token 生成接口：`POST /api/me/token` 与 `POST /api/users/{id}/token`；token 仅用于 CLI、模型或程序代表账号调用 API。
- Web 登录后可直接编辑订阅；CLI/API 可用 token，也可通过用户名 + 密码文件先登录后操作。

## 0.1.4 - 2026-08-19

- 新增登录页 gate：配置管理员 token 或用户后，未登录访问 `/` 只显示登录页，不能直接进入 Observatory。
- 新增 `/api/login` / `/api/logout` cookie 登录流程；`/api/stats`、`/api/events`、schema、platforms、subscriptions 等读取 API 在需要登录时会返回 401。
- 主题切换按钮从“黑底/白底”改为“☾ 夜间 / ☀ 日间”。

## 0.1.3 - 2026-08-19

- 修复来源联动高级事件类型列表：现在会合并平台 action catalog 与当前已观察到的该来源事件类型。
- GitHub action catalog 补充 `workflow_run.requested` 与 `workflow_run.in_progress`，避免真实 webhook 事件在高级筛选中缺失。
- 新增轻量登录与用户管理骨架（0.1.5 已修正为账号密码网页登录 + API Token 机制）：`/api/session`、`/api/users`、CLI `api create-user`，token 只返回一次且服务端只存 hash。
- Subscription 增加 `owner_user_id`，为后续用户数据隔离打基础；member token 创建/读取订阅时按 owner 隔离，bootstrap/admin token 可管理全部。

## 0.1.2 - 2026-08-19

- Observatory 顶层筛选收敛为 `source` 与时间下拉框；事件类型、订阅/渠道、关键词和自定义起止时间移入“高级选项”。
- 高级事件类型改为随来源联动的多选 checkbox，订阅/渠道也按来源联动，可组合过滤更复杂场景。
- Platform actions 中的 action chip 可点击打开详情，展示 action kind、target types、捕获方式、webhook events 与 API 大致含义。
- 页面头部新增 GitHub 与 Docs 图标链接，并增加黑底/白底主题切换，主题偏好保存在浏览器本地。

## 0.1.1 - 2026-08-19

- 新增开放式 `CarrierTarget`、`ActionDescriptor` 与 `ActorDescriptor`，把订阅和事件明确建模为“动作 + 发起人/角色 + 承载目标”。
- `Subscription` 新增 `scope` 与 `actions`，并从旧字段 `target` / `event_kinds` 自动派生，保持旧客户端兼容。
- `ChatEvent` 新增 `action`、`actor`、`actor_role` 与 `target`，平台 adapter 会写入真实 action target chain，例如 repo → PR → comment 或 stream → topic → message，并可保留 maintainer/member/bot/moderator 等发起人角色。
- `/api/platforms` 的 action catalog 新增 `target_types`，前端可以展示每类 action 通常挂载在哪些承载目标上。
- Observatory Event Stream 新增 Target 列；事件详情显示 `Action`、`Action target`、`Target chain`；Subscriptions 编辑页可以查看/编辑 scope leaf。

## 0.1.0 - 2026-08-19

第一个完整 Event Hub 版本。

- 将默认运行态迁移到 ChatArch 内部：`$CHATARCH_HOME/chatevent/` 或 `~/.chatarch/chatevent/`。
- 新增 `chatevent paths --json`，用于回读数据库、secret 目录和旧库迁移状态，不输出 token 值。
- 默认数据库改为 `<chatarch-home>/chatevent/events.db`；首次默认启动会把旧版 `~/.chatevent/events.db` 复制到新位置，旧文件保留。
- 新增默认管理员 token 文件 `<chatarch-home>/chatevent/secrets/admin-token`，并保留 `CHATEVENT_ADMIN_TOKEN` / `CHATEVENT_ADMIN_TOKEN_FILE` 覆盖。
- 提供 Web Observatory：事件流、订阅、平台 action 目录、日期筛选、搜索、source/kind 筛选和事件详情。
- 提供 REST API 与 `chatevent api ...` CLI 对应，用于查询事件、写入标准事件、读取/编辑订阅、按 checkpoint 消费事件。
- 支持 Discourse、Zulip、Gitea、GitHub 的官方 webhook / event queue / API cursor 风格 normalizer。
- 公开 MkDocs 双语文档与 GitHub Pages 发布流程。

## 0.0.1 - 2026-08-18

- 初始事件 envelope 和 monitor protocol 占位版本。
