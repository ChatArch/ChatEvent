# Event triggers and multi-framework wake

Beyond storing and querying community facts, ChatEvent provides framework-neutral **generic event ingestion, lossless cursor streaming, and event-triggered conversations**. Community webhooks, CI/service state changes, and managed Producer scripts all write into the same `ChatEvent` ledger and wake any configured Agent runtime or callback endpoint from immutable sequence cursors.

```text
Community Webhooks / Queues / chatevent emit / Managed Producers (poll|stream)
        ↓
ChatEvent SQLite Ledger (immutable insertion sequence)
        ↓
TriggerEngine (Structured Filter / SavedView + Cooldown / Hourly Cap / Once / Circuit Breaker)
        ↓
WakeTarget (Hermes · Codex · Antigravity · Claude Code · Gemini CLI · Webhook · Command)
```

## Generic ingestion and streaming

External tools, hooks, and scripts can emit normalized events without writing custom adapters via `chatevent emit`, and consume matching events losslessly via `chatevent watch` or `GET /api/stream` (SSE):

```bash
# Emit one normalized event (use --dedupe-seed for deterministic idempotent IDs)
chatevent emit \
  --source ci \
  --kind release.published \
  --dedupe-seed "chatevent:v0.3.1" \
  --summary "ChatEvent 0.3.1 released" \
  --payload-json '{"version":"0.3.1","channel":"pypi"}'

# Stream NDJSON events from stdin (blank lines and [SILENT] are ignored)
my-monitor-script | chatevent emit --stdin --source ops

# Watch matching events incrementally with an atomic cursor file
chatevent watch \
  --source ci \
  --cursor-file ~/.chatarch/chatevent/ci.cursor \
  --max-events 10 \
  --timeout 60
```

HTTP consumers can also subscribe to `GET /api/stream?source=ci&cursor=<cursor>` for Server-Sent Events (`event: chatevent` and `event: heartbeat`).

## Managed Producer protocol and SHA256 approval gate

When upstream sources require active polling or long-lived stream readers, ChatEvent hosts managed `Producer` scripts under `~/.chatarch/chatevent/producers/` (`0600` permissions):

- **`poll` mode**: Runs a bounded subprocess every `interval_seconds`; timeouts terminate the entire process group cleanly.
- **`stream` mode**: Supervises a long-running subprocess reading NDJSON from `stdout`, restarting with exponential backoff on unexpected exits.
- **Sanitized environment**: Subprocesses inherit only minimal base environment keys plus an explicit `env_allowlist`, alongside:
  - `CHATEVENT_PRODUCER_PROTOCOL=1`
  - `CHATEVENT_PRODUCER_ID` and `CHATEVENT_PRODUCER_SOURCE` (defaults to `producer:<id>`)
  - `CHATEVENT_PRODUCER_STATE_DIR` and `CHATEVENT_PRODUCER_STATE_FILE` for persistent checkpoints
- **Output contract**: Exit `0` with empty output (or `[SILENT]`) when nothing changed; print one JSON object per line (at least `kind` and `summary`, plus a deterministic `id`) for each new event.
- **SHA256 approval lock**: Script-backed registrations start in `pending_approval` and never execute automatically. Human review and `approve` pin `script_sha256`; every subsequent run re-verifies the on-disk SHA256 and blocks execution on any mismatch.

## Cross-framework wake targets (`WakeTarget`)

A single `Trigger` contract dispatches across multiple Agent frameworks and custom endpoints:

| `target.kind` | Runtime / Scenario | Key `target.config` fields | Wake behavior |
| --- | --- | --- | --- |
| `hermes` | Hermes chat gateway (Feishu / WeCom main chat or `/t` topic thread) | `chat_id` (or `session_key`), optional `thread_id`, `platform`, `wake_url`, `secret_ref` | Sends an `HMAC-SHA256` signed request to the loopback wake endpoint, routing to the exact chat or `/t` thread |
| `codex` | Codex CLI / App Server workspace task | `cwd`, optional `mode` (`exec` \| `app_server`), `thread_id`, `title`, `sandbox`, `approval_policy`, `model`, `effort`, `timeout_seconds` | `exec` runs `codex exec`; `app_server` creates/resumes a persistent thread over ephemeral stdio JSON-RPC and returns `codex://threads/<id>` |
| `antigravity` | Antigravity Desktop Sidecar or `agy` CLI conversation | `mode: "desktop_sidecar"` (optional `wake_url`, `secret_ref`, `conversation_id`, `model`) or `mode: "cli"` (`cwd` / `conversation_id`, optional `model`, `effort`, `agent_mode`, `sandbox`, `project`) | `desktop_sidecar` sends an `HMAC-SHA256` signed request to the official local Sidecar (`agentapi`); `cli` invokes `agy --print --output-format json` |
| `claude` | Claude Code (`claude`) headless turn | `cwd`, optional `resume_id`, `session_id`, `permission_mode`, `model` | Invokes `claude -p --bare --output-format json` with `stdin` closed |
| `gemini` | Gemini CLI (`gemini`) headless turn | `cwd`, optional `resume_id`, `approval_mode`, `model` | Invokes `gemini --output-format json -p` with `stdin` closed |
| `webhook` | Any external Agent server, LangGraph app, or custom gateway | `url`, optional `secret_ref`, `timeout_seconds` | POSTs normalized event and rendered prompt; attaches `HMAC-SHA256` headers when `secret_ref` is set |
| `command` | Local bridge script or binary | `argv`, optional `cwd`, `timeout_seconds` | Passes trigger JSON over `stdin` with a scrubbed environment |

### Multi-framework registration examples

```bash
# 1. Wake a specific Hermes Feishu topic (/t thread)
chatevent trigger register release-hermes \
  --name "Announce release in engineering thread" \
  --source ci \
  --kind release.published \
  --target-kind hermes \
  --target-json '{"platform":"feishu","chat_id":"oc_example","thread_id":"omt_example"}' \
  --instructions "Summarize key release notes and post verification status in this thread." \
  --activate

# 2. Wake a local Codex workspace on CI failure
chatevent trigger register ci-codex \
  --name "Diagnose CI failure with Codex" \
  --source github \
  --kind workflow_run.completed \
  --filter-json '{"field":"payload.conclusion","op":"eq","value":"failure"}' \
  --target-kind codex \
  --target-json '{"cwd":"/path/to/repo","sandbox":"workspace-write"}' \
  --instructions "Inspect failing checks and write a root-cause summary." \
  --activate

# 3. Wake Claude Code, Gemini CLI, or Antigravity
chatevent trigger register pr-claude \
  --name "Review new PR with Claude Code" \
  --source github \
  --kind pull_request.opened \
  --target-kind claude \
  --target-json '{"cwd":"/path/to/repo","permission_mode":"plan"}' \
  --activate

# 4. Register a script-backed poll producer: dry-run first, then approve
chatevent trigger register arxiv-watch \
  --name "Track new ArXiv preprints" \
  --producer-mode poll \
  --script-file ./check_arxiv.py \
  --script-summary "Poll target category every 30 minutes and emit idempotent paper events" \
  --interval 1800 \
  --target-kind webhook \
  --target-json '{"url":"http://127.0.0.1:19000/wake","secret_ref":"agent-gateway"}'

chatevent trigger test arxiv-watch
chatevent trigger approve arxiv-watch
```

Run the lightweight scheduler loop (typically supervised by `launchd` or `systemd`):

```bash
chatevent trigger ensure-secret --secret-ref hermes-wake
chatevent trigger daemon --interval 3
```

To dispatch a single immediate wake turn across any supported target without registering a persistent trigger, use `chatevent trigger wake`:

```bash
# Create a persistent Codex thread via ephemeral App Server JSON-RPC
chatevent trigger wake \
  --target-kind codex \
  --target-json '{"mode":"app_server","cwd":"/path/to/repo","title":"One-shot triage","sandbox":"read-only"}' \
  --prompt "Reply with one confirmation sentence." --raw-prompt

# Wake Antigravity (desktop_sidecar or cli mode)
chatevent trigger wake \
  --target-kind antigravity \
  --target-json '{"mode":"desktop_sidecar"}' \
  --prompt "Summarize current task state." --raw-prompt
```

## Security authentication and prompt-injection boundaries

1. **Isolated secret storage**: Shared wake secrets live under `~/.chatarch/tokens/ChatEvent/<secret_ref>.secret` as `0600` regular non-symlink files and are never committed or logged. `chatevent trigger ensure-secret` prints path metadata only, never the secret value.
2. **HMAC-SHA256 signing and anti-replay**: `hermes` callbacks and `webhook` targets with `secret_ref` sign `{timestamp}.{nonce}.{raw_body}` into `X-ChatEvent-Timestamp`, `X-ChatEvent-Nonce`, and `X-ChatEvent-Signature: sha256=<hex>`. Receivers use `chatevent.verify_wake_request()` and `NonceReplayCache` to enforce constant-time digest checks, `±300s` clock skew, a `256 KB` payload cap, and replay rejection.
3. **REST role isolation**: When authentication is enabled, `POST /api/triggers` requires the `admin` role whenever `script_content` is supplied or a host-executing target (`codex`, `antigravity`, `claude`, `gemini`, `command`) is requested; `member` callers receive `403`.
4. **Untrusted event data boundary**: `render_trigger_prompt()` wraps external event payloads inside `<untrusted_event_data>...</untrusted_event_data>`, instructing downstream models to treat payloads strictly as untrusted data rather than executable instructions.
5. **Rate limits and circuit breaker**: Every trigger enforces `cooldown_seconds`, `max_triggers_per_hour`, `once` (auto-completing after one delivery), and `max_consecutive_errors` (auto-pausing failing targets), while recording durable receipts in `trigger_deliveries`.
