# CLI Tree

Generated directly from the current source via `chatevent --tree`; `chatevent --tree-brief` keeps the same nodes without parameter signatures. The CLI uses ChatStyle rendering with argparse execution.

```text
chatevent
├── --help  # Show this message and exit.
├── --tree  # Print the registered CLI tree.
├── --tree-brief  # Print the registered CLI tree without parameter signatures.
├── --version  # Print package version.
├── api  # Call a running ChatEvent REST API server.
│   ├── create-token [USER-ID] [--base-url BASE-URL] [--timeout TIMEOUT] [--admin-token ADMIN-TOKEN] [--username USERNAME] [--password-file PASSWORD-FILE]  # POST /api/me/token or /api/users/{id}/token.
│   ├── create-user <USERNAME> [--new-password-file NEW-PASSWORD-FILE] [--display-name DISPLAY-NAME] [--role ROLE] [--base-url BASE-URL] [--timeout TIMEOUT] [--admin-token ADMIN-TOKEN] [--username USERNAME] [--password-file PASSWORD-FILE]  # POST /api/users.
│   ├── delete-subscription <ID> [--base-url BASE-URL] [--timeout TIMEOUT] [--admin-token ADMIN-TOKEN] [--username USERNAME] [--password-file PASSWORD-FILE]  # DELETE /api/subscriptions/{id}.
│   ├── delete-user <ID> [--base-url BASE-URL] [--timeout TIMEOUT] [--admin-token ADMIN-TOKEN] [--username USERNAME] [--password-file PASSWORD-FILE]  # DELETE /api/users/{id}.
│   ├── delete-view <ID> [--base-url BASE-URL] [--timeout TIMEOUT] [--admin-token ADMIN-TOKEN] [--username USERNAME] [--password-file PASSWORD-FILE]  # DELETE /api/views/{id}.
│   ├── event <DEDUPE-KEY> [--base-url BASE-URL] [--timeout TIMEOUT] [--admin-token ADMIN-TOKEN] [--username USERNAME] [--password-file PASSWORD-FILE]  # GET /api/events/{dedupe_key}.
│   ├── events [--source SOURCE] [--kind KIND] [--subscription-id SUBSCRIPTION-ID] [--q Q] [--since SINCE] [--days DAYS] [--from FROM] [--to TO] [--limit LIMIT] [--base-url BASE-URL] [--timeout TIMEOUT] [--admin-token ADMIN-TOKEN] [--username USERNAME] [--password-file PASSWORD-FILE]  # GET /api/events.
│   ├── health [--base-url BASE-URL] [--timeout TIMEOUT] [--admin-token ADMIN-TOKEN] [--username USERNAME] [--password-file PASSWORD-FILE]  # GET /api/health.
│   ├── platforms [--base-url BASE-URL] [--timeout TIMEOUT] [--admin-token ADMIN-TOKEN] [--username USERNAME] [--password-file PASSWORD-FILE]  # GET /api/platforms.
│   ├── query [--filter-file FILTER-FILE] [--filter-json FILTER-JSON] [--view-id VIEW-ID] [--source SOURCE] [--kind KIND] [--subscription-id SUBSCRIPTION-ID] [--sort SORT] [--cursor CURSOR] [--limit LIMIT] [--base-url BASE-URL] [--timeout TIMEOUT] [--admin-token ADMIN-TOKEN] [--username USERNAME] [--password-file PASSWORD-FILE]  # GET /api/query with stable cursor paging.
│   ├── record-json <FILE> [--base-url BASE-URL] [--timeout TIMEOUT] [--admin-token ADMIN-TOKEN] [--username USERNAME] [--password-file PASSWORD-FILE]  # POST /api/events.
│   ├── save-subscription <FILE> [--base-url BASE-URL] [--timeout TIMEOUT] [--admin-token ADMIN-TOKEN] [--username USERNAME] [--password-file PASSWORD-FILE]  # POST /api/subscriptions.
│   ├── save-view <FILE> [--base-url BASE-URL] [--timeout TIMEOUT] [--admin-token ADMIN-TOKEN] [--username USERNAME] [--password-file PASSWORD-FILE]  # POST /api/views.
│   ├── schema <EVENT|SUBSCRIPTION> [--base-url BASE-URL] [--timeout TIMEOUT] [--admin-token ADMIN-TOKEN] [--username USERNAME] [--password-file PASSWORD-FILE]  # GET /api/schema/{kind}.
│   ├── session [--base-url BASE-URL] [--timeout TIMEOUT] [--admin-token ADMIN-TOKEN] [--username USERNAME] [--password-file PASSWORD-FILE]  # GET /api/session.
│   ├── stats [--base-url BASE-URL] [--timeout TIMEOUT] [--admin-token ADMIN-TOKEN] [--username USERNAME] [--password-file PASSWORD-FILE]  # GET /api/stats.
│   ├── subscription <ID> [--base-url BASE-URL] [--timeout TIMEOUT] [--admin-token ADMIN-TOKEN] [--username USERNAME] [--password-file PASSWORD-FILE]  # GET /api/subscriptions/{id}.
│   ├── subscriptions [--enabled ENABLED] [--base-url BASE-URL] [--timeout TIMEOUT] [--admin-token ADMIN-TOKEN] [--username USERNAME] [--password-file PASSWORD-FILE]  # GET /api/subscriptions.
│   ├── update-view <ID> <FILE> [--base-url BASE-URL] [--timeout TIMEOUT] [--admin-token ADMIN-TOKEN] [--username USERNAME] [--password-file PASSWORD-FILE]  # PUT /api/views/{id}.
│   ├── users [--base-url BASE-URL] [--timeout TIMEOUT] [--admin-token ADMIN-TOKEN] [--username USERNAME] [--password-file PASSWORD-FILE]  # GET /api/users.
│   ├── view <ID> [--base-url BASE-URL] [--timeout TIMEOUT] [--admin-token ADMIN-TOKEN] [--username USERNAME] [--password-file PASSWORD-FILE]  # GET /api/views/{id}.
│   └── views [--base-url BASE-URL] [--timeout TIMEOUT] [--admin-token ADMIN-TOKEN] [--username USERNAME] [--password-file PASSWORD-FILE]  # GET /api/views.
├── capture  # Run bounded official platform capture passes.
│   ├── discourse-topic-backfill [--db DB] [--base-url BASE-URL] [--topic-id TOPIC-ID] [--limit LIMIT] [--timeout TIMEOUT] [--subscription-id SUBSCRIPTION-ID] [--api-key-env API-KEY-ENV] [--api-username API-USERNAME]  # Read a bounded current Discourse topic/posts snapshot.
│   ├── subscription-once [--db DB] [--env-file ENV-FILE] [--subscription-id SUBSCRIPTION-ID] [--limit LIMIT] [--timeout TIMEOUT]  # Run one capture pass for a saved subscription.
│   ├── voice-backfill [--db DB] [--env-file ENV-FILE] [--base-url BASE-URL] [--token-env TOKEN-ENV] [--all] [--limit LIMIT] [--timeout TIMEOUT] [--subscription-id SUBSCRIPTION-ID]  # Backfill Speakr/ChatVoice talk metadata through the read-only data API.
│   ├── voice-once [--db DB] [--env-file ENV-FILE] [--base-url BASE-URL] [--token-env TOKEN-ENV] [--since SINCE] [--limit LIMIT] [--timeout TIMEOUT] [--subscription-id SUBSCRIPTION-ID]  # Capture one incremental Speakr/ChatVoice metadata poll.
│   ├── watch-zulip-topic [--db DB] [--stream STREAM] [--topic TOPIC] [--assignment-id ASSIGNMENT-ID] [--interval-seconds INTERVAL-SECONDS] [--expires-at EXPIRES-AT] [--ttl-seconds TTL-SECONDS] [--hot-until HOT-UNTIL] [--reason REASON] [--subscription-id SUBSCRIPTION-ID]  # Create a temporary Zulip stream/topic watch subscription.
│   ├── x-status [--db DB] [--url URL] [--timeout TIMEOUT] [--subscription-id SUBSCRIPTION-ID] [--proxy-env-file PROXY-ENV-FILE]  # Capture one public X status URL through the web/oEmbed path.
│   ├── x-user [--db DB] [--handle HANDLE] [--limit LIMIT] [--days DAYS] [--timeout TIMEOUT] [--subscription-id SUBSCRIPTION-ID] [--proxy-env-file PROXY-ENV-FILE]  # Capture recent public posts from one X user page.
│   └── zulip-once [--db DB] [--env-file ENV-FILE] [--stream STREAM] [--topic TOPIC] [--content CONTENT] [--timeout TIMEOUT] [--subscription-id SUBSCRIPTION-ID]  # Official Zulip event-queue capture pass.
├── community  # Operate the opt-in community capture and dispatch companion.
│   ├── serve [--config CONFIG]  # Run companion.
│   ├── status [--config CONFIG]  # Show private state counters.
│   └── worker [--config CONFIG]  # Run an outbound agent worker.
├── emit [--kind KIND] [--source SOURCE] [--id ID] [--dedupe-seed DEDUPE-SEED] [--capture-mode CAPTURE-MODE] [--instance INSTANCE] [--subscription-id SUBSCRIPTION-ID] [--target TARGET] [--conversation-id CONVERSATION-ID] [--subject-id SUBJECT-ID] [--subject-type SUBJECT-TYPE] [--actor-id ACTOR-ID] [--actor-display ACTOR-DISPLAY] [--actor-role ACTOR-ROLE] [--url URL] [--summary SUMMARY] [--payload-json PAYLOAD-JSON] [--metadata-json METADATA-JSON] [--tag TAG] [--stdin] [--db DB] [--base-url BASE-URL] [--timeout TIMEOUT] [--admin-token ADMIN-TOKEN] [--username USERNAME] [--password-file PASSWORD-FILE]  # Emit one generic ChatEvent or a stdin NDJSON stream into local SQLite or a remote server.
├── paths [--json]  # Show ChatArch-owned runtime paths.
├── platforms [--json]  # List supported platforms and action kinds.
├── record-json <FILE> [--db DB]  # Validate and write one local ChatEvent JSON file.
├── schema <EVENT|SUBSCRIPTION>  # Print local JSON Schema contracts.
├── serve [--host HOST] [--port PORT] [--db DB]  # Run the local Event Observatory and REST API.
├── trigger  # Manage ChatEvent producers, delivery triggers, and multi-runtime wake dispatch.
│   ├── approve <ID> [--sha256 SHA256] [--db DB]  # Approve and activate a pending script producer + trigger.
│   ├── daemon [--db DB] [--interval INTERVAL]  # Run the lightweight ChatEvent trigger and producer scheduler loop.
│   ├── deliveries <ID> [--limit LIMIT] [--db DB]  # List durable wake delivery receipts for a trigger.
│   ├── ensure-secret [--secret-ref SECRET-REF]  # Ensure a 0600 shared HMAC wake secret exists in ~/.chatarch/tokens/ChatEvent/ (prints metadata only).
│   ├── list [--db DB] [--status STATUS] [--target-kind TARGET-KIND]  # List registered triggers and linked producers.
│   ├── pause <ID> [--db DB]  # Pause an active trigger (and its linked producer).
│   ├── register <ID> [--name NAME] [--target-kind TARGET-KIND] [--target-json TARGET-JSON] [--source SOURCE] [--kind KIND] [--view-id VIEW-ID] [--filter-json FILTER-JSON] [--instructions INSTRUCTIONS] [--deliver-only] [--producer-mode PRODUCER-MODE] [--script-file SCRIPT-FILE] [--script-summary SCRIPT-SUMMARY] [--interval INTERVAL] [--timeout TIMEOUT] [--cooldown COOLDOWN] [--max-per-hour MAX-PER-HOUR] [--once] [--activate] [--db DB]  # Register a trigger (with optional script producer) into ChatEvent.
│   ├── remove <ID> [--db DB]  # Remove a trigger and clean up unreferenced producer script.
│   ├── resume <ID> [--db DB]  # Resume a paused trigger (verifying script SHA256).
│   ├── show <ID> [--db DB]  # Show one trigger, linked producer, and script preview.
│   ├── test <ID> [--db DB]  # Dry-run a trigger or producer once without waking targets.
│   ├── tick [--db DB]  # Run one bounded producer + trigger evaluation pass.
│   └── wake [--target-kind TARGET-KIND] [--target-json TARGET-JSON] [--prompt PROMPT] [--prompt-file PROMPT-FILE] [--name NAME] [--source SOURCE] [--kind KIND] [--raw-prompt] [--db DB]  # Dispatch one direct multi-runtime wake turn (codex, antigravity, hermes, claude, gemini, webhook, command).
└── watch [--db DB] [--base-url BASE-URL] [--view-id VIEW-ID] [--filter-json FILTER-JSON] [--filter-file FILTER-FILE] [--source SOURCE] [--kind KIND] [--subscription-id SUBSCRIPTION-ID] [--cursor CURSOR] [--cursor-file CURSOR-FILE] [--from-start] [--poll-interval POLL-INTERVAL] [--limit LIMIT] [--max-events MAX-EVENTS] [--timeout TIMEOUT] [--api-timeout API-TIMEOUT] [--admin-token ADMIN-TOKEN] [--username USERNAME] [--password-file PASSWORD-FILE]  # Stream matching events incrementally as NDJSON using monotonic sequence cursors.
```
