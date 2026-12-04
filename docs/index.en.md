# ChatEvent

ChatEvent captures actions from authorized communities and external sources, stores normalized events with immutable sequence cursors, and exposes them through the Web Observatory, CLI, SSE stream, and cross-framework triggers. **Acquisition settings choose what to collect; saved views choose what to read; triggers choose when and which Agent runtime to wake.**

```text
Platform webhook / queue / emit / Producer → ChatEvent (SQLite) → Query / SSE / Multi-framework Trigger wake
```

<div class="grid cards" markdown>

- **Connect a community**

    Configure Zulip's official event queue, signed Discourse webhooks, or read-only topic backfill.

    [Acquisition setup](monitoring.md) · [Action coverage](platform-actions.md)

- **Filter relevant facts**

    Combine source, action, actor, target, tags, and time; filter before pagination and save reusable views.

    [Filtering and views](filtering.md)

- **Stream and wake Agent runtimes**

    Consume facts via lossless sequence cursors and SSE, or wake Hermes, Codex, Antigravity, Claude Code, Gemini CLI, and Webhooks via signed triggers.

    [Event triggers](triggers.md) · [Quick start](quickstart.md) · [API reference](reference.md)

- **Discover the interfaces**

    Inspect actual command and interface trees plus implementation status, rather than inferring capture support from a platform catalog.

    [CLI tree](cli-tree.md) · [Interface tree](interface-tree.md) · [Changelog](changelog.md)

</div>

## Runtime and boundaries

The default database is `<chatarch-home>/chatevent/events.db` under ChatEnv, compatible with `$CHATARCH_HOME/chatevent/events.db` and `~/.chatarch/chatevent/events.db`. Use `chatevent paths --json` for the effective paths and `chatevent --tree` for the actual commands.

Saving a `Subscription` does not start a collector. Script-backed `Producer` entries remain in `pending_approval` until their `SHA256` digest is approved, and wake callbacks use `0600` shared `HMAC-SHA256` secrets with anti-replay verification. Platform `capture_status` distinguishes implemented actions from catalog-only entries. Capture is bounded by the configured principal's platform permissions; query filters cannot widen access. Voice capture remains metadata-only.
