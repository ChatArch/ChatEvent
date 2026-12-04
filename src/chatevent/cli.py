"""Command line interface for ChatEvent."""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path

import click
from chatstyle import render_click_tree

from . import __version__


def _option(*decls: str, **kwargs: object) -> click.Option:
    return click.Option(list(decls), **kwargs)


def _argument(name: str, **kwargs: object) -> click.Argument:
    return click.Argument([name], **kwargs)


def _command(
    name: str,
    help_text: str,
    params: Sequence[click.Parameter] = (),
) -> click.Command:
    return click.Command(name, help=help_text, params=list(params))


def _build_tree_command() -> click.Group:
    root = click.Group("chatevent", help="ChatArch collaboration Event Hub")
    root.params.extend(
        [
            _option("--tree", is_flag=True, help="Print the registered CLI tree."),
            _option(
                "--tree-brief",
                is_flag=True,
                help="Print the registered CLI tree without parameter signatures.",
            ),
            _option("--version", is_flag=True, help="Print package version."),
        ]
    )
    root.add_command(
        _command(
            "paths",
            "Show ChatArch-owned runtime paths.",
            [_option("--json", is_flag=True, help="Print paths as JSON.")],
        )
    )
    root.add_command(
        _command(
            "serve",
            "Run the local Event Observatory and REST API.",
            [
                _option("--host", metavar="HOST"),
                _option("--port", metavar="PORT"),
                _option("--db", metavar="DB"),
            ],
        )
    )
    root.add_command(
        _command(
            "schema",
            "Print local JSON Schema contracts.",
            [_argument("event|subscription")],
        )
    )
    community = click.Group("community", help="Operate the opt-in community capture and dispatch companion.")
    for name in ("serve", "status", "worker"):
        community.add_command(_command(name, {"serve": "Run companion.", "status": "Show private state counters.", "worker": "Run an outbound agent worker."}[name],
                                       [_option("--config", metavar="FILE", help="Private companion configuration file.")]))
    root.add_command(community)
    root.add_command(
        _command(
            "platforms",
            "List supported platforms and action kinds.",
            [_option("--json", is_flag=True, help="Print the platform catalog as JSON.")],
        )
    )
    root.add_command(
        _command(
            "record-json",
            "Validate and write one local ChatEvent JSON file.",
            [_argument("FILE"), _option("--db", metavar="DB")],
        )
    )
    root.add_command(
        _command(
            "emit",
            "Emit one generic ChatEvent or a stdin NDJSON stream into local SQLite or a remote server.",
            [
                _option("--kind", metavar="KIND"),
                _option("--source", metavar="SOURCE"),
                _option("--id", metavar="ID"),
                _option("--dedupe-seed", metavar="SEED"),
                _option("--capture-mode", metavar="MODE"),
                _option("--instance", metavar="INSTANCE"),
                _option("--subscription-id", metavar="ID"),
                _option("--target", metavar="TARGET"),
                _option("--conversation-id", metavar="ID"),
                _option("--subject-id", metavar="ID"),
                _option("--subject-type", metavar="TYPE"),
                _option("--actor-id", metavar="ID"),
                _option("--actor-display", metavar="NAME"),
                _option("--actor-role", metavar="ROLE"),
                _option("--url", metavar="URL"),
                _option("--summary", metavar="TEXT"),
                _option("--payload-json", metavar="JSON"),
                _option("--metadata-json", metavar="JSON"),
                _option("--tag", metavar="TAG"),
                _option("--stdin", is_flag=True, help="Read NDJSON events line-by-line from stdin."),
                _option("--db", metavar="DB"),
                _option("--base-url", metavar="URL"),
                _option("--timeout", metavar="SECONDS"),
                _option("--admin-token", metavar="TOKEN"),
                _option("--username", metavar="USERNAME"),
                _option("--password-file", metavar="FILE"),
            ],
        )
    )
    root.add_command(
        _command(
            "watch",
            "Stream matching events incrementally as NDJSON using monotonic sequence cursors.",
            [
                _option("--db", metavar="DB"),
                _option("--base-url", metavar="URL"),
                _option("--view-id", metavar="ID"),
                _option("--filter-json", metavar="JSON"),
                _option("--filter-file", metavar="FILE"),
                _option("--source", metavar="SOURCE"),
                _option("--kind", metavar="KIND"),
                _option("--subscription-id", metavar="ID"),
                _option("--cursor", metavar="CURSOR"),
                _option("--cursor-file", metavar="FILE"),
                _option("--from-start", is_flag=True, help="Replay from the beginning when no cursor exists."),
                _option("--poll-interval", metavar="SECONDS"),
                _option("--limit", metavar="N"),
                _option("--max-events", metavar="N"),
                _option("--timeout", metavar="SECONDS"),
                _option("--api-timeout", metavar="SECONDS"),
                _option("--admin-token", metavar="TOKEN"),
                _option("--username", metavar="USERNAME"),
                _option("--password-file", metavar="FILE"),
            ],
        )
    )

    trigger_group = click.Group(
        "trigger",
        help="Manage ChatEvent producers, delivery triggers, and multi-runtime wake dispatch.",
    )
    trigger_group.add_command(
        _command(
            "list",
            "List registered triggers and linked producers.",
            [
                _option("--db", metavar="DB"),
                _option("--status", metavar="STATUS"),
                _option("--target-kind", metavar="KIND"),
            ],
        )
    )
    trigger_group.add_command(
        _command("show", "Show one trigger, linked producer, and script preview.", [_argument("ID"), _option("--db", metavar="DB")])
    )
    trigger_group.add_command(
        _command(
            "register",
            "Register a trigger (with optional script producer) into ChatEvent.",
            [
                _argument("ID"),
                _option("--name", metavar="NAME"),
                _option("--target-kind", metavar="hermes|codex|antigravity|claude|gemini|webhook|command"),
                _option("--target-json", metavar="JSON"),
                _option("--source", metavar="SOURCE"),
                _option("--kind", metavar="KIND"),
                _option("--view-id", metavar="ID"),
                _option("--filter-json", metavar="JSON"),
                _option("--instructions", metavar="TEXT"),
                _option("--deliver-only", is_flag=True),
                _option("--producer-mode", metavar="poll|stream"),
                _option("--script-file", metavar="FILE"),
                _option("--script-summary", metavar="TEXT"),
                _option("--interval", metavar="SECONDS"),
                _option("--timeout", metavar="SECONDS"),
                _option("--cooldown", metavar="SECONDS"),
                _option("--max-per-hour", metavar="N"),
                _option("--once", is_flag=True),
                _option("--activate", is_flag=True),
                _option("--db", metavar="DB"),
            ],
        )
    )
    trigger_group.add_command(
        _command(
            "approve",
            "Approve and activate a pending script producer + trigger.",
            [_argument("ID"), _option("--sha256", metavar="HEX"), _option("--db", metavar="DB")],
        )
    )
    for sub_name, sub_help in (
        ("pause", "Pause an active trigger (and its linked producer)."),
        ("resume", "Resume a paused trigger (verifying script SHA256)."),
        ("remove", "Remove a trigger and clean up unreferenced producer script."),
        ("test", "Dry-run a trigger or producer once without waking targets."),
    ):
        trigger_group.add_command(_command(sub_name, sub_help, [_argument("ID"), _option("--db", metavar="DB")]))
    trigger_group.add_command(
        _command(
            "deliveries",
            "List durable wake delivery receipts for a trigger.",
            [_argument("ID"), _option("--limit", metavar="N"), _option("--db", metavar="DB")],
        )
    )
    trigger_group.add_command(
        _command("tick", "Run one bounded producer + trigger evaluation pass.", [_option("--db", metavar="DB")])
    )
    trigger_group.add_command(
        _command(
            "daemon",
            "Run the lightweight ChatEvent trigger and producer scheduler loop.",
            [_option("--db", metavar="DB"), _option("--interval", metavar="SECONDS")],
        )
    )
    trigger_group.add_command(
        _command(
            "ensure-secret",
            "Ensure a 0600 shared HMAC wake secret exists in ~/.chatarch/tokens/ChatEvent/ (prints metadata only).",
            [_option("--secret-ref", metavar="NAME")],
        )
    )
    trigger_group.add_command(
        _command(
            "wake",
            "Dispatch one direct multi-runtime wake turn (codex, antigravity, hermes, claude, gemini, webhook, command).",
            [
                _option("--target-kind", metavar="hermes|codex|antigravity|claude|gemini|webhook|command"),
                _option("--target-json", metavar="JSON"),
                _option("--prompt", metavar="TEXT"),
                _option("--prompt-file", metavar="FILE"),
                _option("--name", metavar="NAME"),
                _option("--source", metavar="SOURCE"),
                _option("--kind", metavar="KIND"),
                _option("--raw-prompt", is_flag=True),
                _option("--db", metavar="DB"),
            ],
        )
    )
    root.add_command(trigger_group)

    api = click.Group("api", help="Call a running ChatEvent REST API server.")

    def api_params(extra: Sequence[click.Parameter] = ()) -> list[click.Parameter]:
        return [
            *extra,
            _option("--base-url", metavar="URL", help="ChatEvent API base URL."),
            _option("--timeout", metavar="SECONDS", help="HTTP timeout."),
            _option("--admin-token", metavar="TOKEN", help="Account API token."),
            _option("--username", metavar="USERNAME", help="Username login fallback."),
            _option("--password-file", metavar="FILE", help="Password file login fallback."),
        ]

    for name, help_text in (
        ("health", "GET /api/health."),
        ("stats", "GET /api/stats."),
        ("platforms", "GET /api/platforms."),
        ("session", "GET /api/session."),
        ("users", "GET /api/users."),
    ):
        api.add_command(_command(name, help_text, api_params()))
    api.add_command(
        _command(
            "create-user",
            "POST /api/users.",
            api_params(
                [
                    _argument("USERNAME"),
                    _option("--new-password-file", metavar="FILE"),
                    _option("--display-name", metavar="NAME"),
                    _option("--role", metavar="admin|member"),
                ]
            ),
        )
    )
    api.add_command(
        _command(
            "create-token",
            "POST /api/me/token or /api/users/{id}/token.",
            api_params([_argument("USER_ID", required=False)]),
        )
    )
    api.add_command(
        _command("delete-user", "DELETE /api/users/{id}.", api_params([_argument("ID")]))
    )
    api.add_command(
        _command("schema", "GET /api/schema/{kind}.", api_params([_argument("event|subscription")]))
    )
    api.add_command(
        _command(
            "subscriptions",
            "GET /api/subscriptions.",
            api_params([_option("--enabled", metavar="true|false")]),
        )
    )
    api.add_command(
        _command("subscription", "GET /api/subscriptions/{id}.", api_params([_argument("ID")]))
    )
    api.add_command(
        _command(
            "events",
            "GET /api/events.",
            api_params(
                [
                    _option("--source", metavar="SOURCE"),
                    _option("--kind", metavar="KIND"),
                    _option("--subscription-id", metavar="ID"),
                    _option("--q", metavar="QUERY"),
                    _option("--since", metavar="TIMESTAMP"),
                    _option("--days", metavar="N"),
                    _option("--from", metavar="TIMESTAMP"),
                    _option("--to", metavar="TIMESTAMP"),
                    _option("--limit", metavar="N"),
                ]
            ),
        )
    )
    api.add_command(
        _command("event", "GET /api/events/{dedupe_key}.", api_params([_argument("DEDUPE_KEY")]))
    )
    api.add_command(_command("query", "GET /api/query with stable cursor paging.", api_params([
        _option("--filter-file", metavar="FILE"), _option("--filter-json", metavar="JSON"),
        _option("--view-id", metavar="ID"), _option("--source", metavar="SOURCE"),
        _option("--kind", metavar="KIND"), _option("--subscription-id", metavar="ID"),
        _option("--sort", metavar="asc|desc"), _option("--cursor", metavar="CURSOR"),
        _option("--limit", metavar="N"),
    ])))
    api.add_command(_command("views", "GET /api/views.", api_params()))
    api.add_command(_command("view", "GET /api/views/{id}.", api_params([_argument("ID")])))
    api.add_command(_command("save-view", "POST /api/views.", api_params([_argument("FILE")])))
    api.add_command(_command("update-view", "PUT /api/views/{id}.", api_params([_argument("ID"), _argument("FILE")])))
    api.add_command(_command("delete-view", "DELETE /api/views/{id}.", api_params([_argument("ID")])))
    api.add_command(
        _command("record-json", "POST /api/events.", api_params([_argument("FILE")]))
    )
    api.add_command(
        _command("save-subscription", "POST /api/subscriptions.", api_params([_argument("FILE")]))
    )
    api.add_command(
        _command(
            "delete-subscription",
            "DELETE /api/subscriptions/{id}.",
            api_params([_argument("ID")]),
        )
    )
    root.add_command(api)

    capture = click.Group("capture", help="Run bounded official platform capture passes.")
    capture.add_command(
        _command(
            "voice-backfill",
            "Backfill Speakr/ChatVoice talk metadata through the read-only data API.",
            [
                _option("--db", metavar="DB"),
                _option("--env-file", metavar="FILE"),
                _option("--base-url", metavar="URL"),
                _option("--token-env", metavar="ENV"),
                _option("--all", "all_talks", is_flag=True, help="Capture all talks returned by the current account list endpoint."),
                _option("--limit", metavar="N"),
                _option("--timeout", metavar="SECONDS"),
                _option("--subscription-id", metavar="ID"),
            ],
        )
    )
    capture.add_command(
        _command(
            "voice-once",
            "Capture one incremental Speakr/ChatVoice metadata poll.",
            [
                _option("--db", metavar="DB"),
                _option("--env-file", metavar="FILE"),
                _option("--base-url", metavar="URL"),
                _option("--token-env", metavar="ENV"),
                _option("--since", metavar="TIMESTAMP"),
                _option("--limit", metavar="N"),
                _option("--timeout", metavar="SECONDS"),
                _option("--subscription-id", metavar="ID"),
            ],
        )
    )
    capture.add_command(
        _command(
            "zulip-once",
            "Official Zulip event-queue capture pass.",
            [
                _option("--db", metavar="DB"),
                _option("--env-file", metavar="FILE"),
                _option("--stream", metavar="STREAM"),
                _option("--topic", metavar="TOPIC"),
                _option("--content", metavar="TEXT"),
                _option("--timeout", metavar="SECONDS"),
                _option("--subscription-id", metavar="ID"),
            ],
        )
    )
    capture.add_command(_command("discourse-topic-backfill", "Read a bounded current Discourse topic/posts snapshot.", [
        _option("--db", metavar="DB"), _option("--base-url", metavar="URL"),
        _option("--topic-id", metavar="ID"), _option("--limit", metavar="N"),
        _option("--timeout", metavar="SECONDS"), _option("--subscription-id", metavar="ID"),
        _option("--api-key-env", metavar="ENV"), _option("--api-username", metavar="USERNAME"),
    ]))
    capture.add_command(
        _command(
            "watch-zulip-topic",
            "Create a temporary Zulip stream/topic watch subscription.",
            [
                _option("--db", metavar="DB"),
                _option("--stream", metavar="STREAM", required=True),
                _option("--topic", metavar="TOPIC", required=True),
                _option("--assignment-id", metavar="ID", required=True),
                _option("--interval-seconds", metavar="N", required=True),
                _option("--expires-at", metavar="TIMESTAMP"),
                _option("--ttl-seconds", metavar="N"),
                _option("--hot-until", metavar="TIMESTAMP"),
                _option("--reason", metavar="TEXT", required=True),
                _option("--subscription-id", metavar="ID"),
            ],
        )
    )
    capture.add_command(
        _command(
            "subscription-once",
            "Run one capture pass for a saved subscription.",
            [
                _option("--db", metavar="DB"),
                _option("--env-file", metavar="FILE"),
                _option("--subscription-id", metavar="ID", required=True),
                _option("--limit", metavar="N"),
                _option("--timeout", metavar="SECONDS"),
            ],
        )
    )
    capture.add_command(
        _command(
            "x-status",
            "Capture one public X status URL through the web/oEmbed path.",
            [
                _option("--db", metavar="DB"),
                _option("--url", metavar="URL", required=True),
                _option("--timeout", metavar="SECONDS"),
                _option("--subscription-id", metavar="ID"),
                _option("--proxy-env-file", metavar="FILE"),
            ],
        )
    )
    capture.add_command(
        _command(
            "x-user",
            "Capture recent public posts from one X user page.",
            [
                _option("--db", metavar="DB"),
                _option("--handle", metavar="HANDLE", required=True),
                _option("--limit", metavar="N"),
                _option("--days", metavar="N"),
                _option("--timeout", metavar="SECONDS"),
                _option("--subscription-id", metavar="ID"),
                _option("--proxy-env-file", metavar="FILE"),
            ],
        )
    )
    root.add_command(capture)
    return root


def render_cli_tree(*, brief: bool = False) -> str:
    """Render the CLI tree with ChatStyle while preserving the argparse runtime."""

    return render_click_tree(_build_tree_command(), root_name="chatevent", brief=brief)


TREE = render_cli_tree()
TREE_BRIEF = render_cli_tree(brief=True)


def _default_zulip_env_file() -> Path:
    try:
        from chatenv import get_paths

        return Path(get_paths().envs_dir) / "Zulip" / ".env"
    except Exception:
        return Path("~/.chatarch/envs/Zulip/.env").expanduser()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="chatevent",
        description="Capture and inspect normalized collaboration events.",
    )
    parser.add_argument("--tree", action="store_true", help="print the CLI command tree and exit")
    parser.add_argument(
        "--tree-brief",
        action="store_true",
        help="print the CLI command tree without parameter signatures and exit",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    subparsers = parser.add_subparsers(dest="command")

    paths = subparsers.add_parser("paths", help="show ChatArch-owned runtime paths")
    paths.add_argument("--json", action="store_true", help="print paths as JSON")

    serve = subparsers.add_parser("serve", help="run the local Event Observatory")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8765)
    serve.add_argument(
        "--db",
        type=Path,
        default=None,
        help="SQLite path (default: $CHATARCH_HOME/chatevent/events.db or ~/.chatarch/chatevent/events.db)",
    )

    community = subparsers.add_parser("community", help="opt-in community capture and dispatch")
    community_sub = community.add_subparsers(dest="community_command", required=True)
    for name in ("serve", "status", "worker"):
        action = community_sub.add_parser(name)
        action.add_argument("--config", type=Path, required=True)

    schema = subparsers.add_parser("schema", help="print JSON Schema contracts")
    schema.add_argument("kind", choices=("event", "subscription"))

    platforms = subparsers.add_parser(
        "platforms", help="list supported platforms and action kinds"
    )
    platforms.add_argument(
        "--json",
        action="store_true",
        help="print the complete platform catalog as JSON",
    )

    record = subparsers.add_parser("record-json", help="validate and write one ChatEvent JSON file")
    record.add_argument("file", type=Path)
    record.add_argument(
        "--db",
        type=Path,
        default=None,
        help="SQLite path (default: $CHATARCH_HOME/chatevent/events.db or ~/.chatarch/chatevent/events.db)",
    )

    emit = subparsers.add_parser(
        "emit",
        help="emit one generic ChatEvent or a stdin NDJSON stream into SQLite or a remote API",
    )
    emit.add_argument("--kind", default=None, help="dotted event kind (required unless --stdin)")
    emit.add_argument("--source", default="custom", help="event source namespace (default: custom)")
    emit.add_argument("--id", dest="event_id", default=None, help="explicit source-scoped event ID")
    emit.add_argument("--dedupe-seed", default=None, help="deterministic seed used to derive a stable event ID")
    emit.add_argument(
        "--capture-mode",
        default="script",
        help="capture mode (default: script for single emit, stream for --stdin)",
    )
    emit.add_argument("--instance", default=None)
    emit.add_argument("--subscription-id", default=None)
    emit.add_argument("--target", default=None, help="canonical target string (e.g. repo:org/name)")
    emit.add_argument("--conversation-id", default=None)
    emit.add_argument("--subject-id", default=None)
    emit.add_argument("--subject-type", default=None)
    emit.add_argument("--actor-id", default=None)
    emit.add_argument("--actor-display", default=None)
    emit.add_argument("--actor-role", default=None)
    emit.add_argument("--url", default=None)
    emit.add_argument("--summary", default=None, help="short summary stored in payload.summary")
    emit.add_argument("--payload-json", default=None, help="JSON object payload")
    emit.add_argument("--metadata-json", default=None, help="JSON object metadata")
    emit.add_argument("--tag", dest="tags", action="append", default=[], help="event tag (repeatable)")
    emit.add_argument(
        "--stdin",
        action="store_true",
        help="read NDJSON event lines from stdin (blanks and [SILENT] ignored)",
    )
    emit.add_argument(
        "--db",
        type=Path,
        default=None,
        help="local SQLite path (ignored when --base-url is set)",
    )
    emit.add_argument("--base-url", default=None, help="optional remote ChatEvent API base URL")
    emit.add_argument("--timeout", type=float, default=20.0, help="HTTP timeout when using --base-url")
    emit.add_argument("--admin-token", default=os.environ.get("CHATEVENT_ADMIN_TOKEN"))
    emit.add_argument("--username", dest="api_username", default=os.environ.get("CHATEVENT_API_USERNAME"))
    emit.add_argument(
        "--password-file",
        type=Path,
        default=Path(os.environ["CHATEVENT_API_PASSWORD_FILE"]).expanduser()
        if os.environ.get("CHATEVENT_API_PASSWORD_FILE")
        else None,
    )

    watch = subparsers.add_parser(
        "watch",
        help="stream matching events incrementally as NDJSON using monotonic sequence cursors",
    )
    watch.add_argument("--db", type=Path, default=None, help="local SQLite path (ignored when --base-url is set)")
    watch.add_argument("--base-url", default=None, help="optional remote ChatEvent API base URL")
    watch.add_argument("--view-id", default=None, help="saved view ID")
    watch.add_argument("--filter-json", default=None, help="inline JSON filter expression")
    watch.add_argument("--filter-file", type=Path, default=None, help="path to JSON filter expression")
    watch.add_argument("--source", default=None)
    watch.add_argument("--kind", default=None)
    watch.add_argument("--subscription-id", default=None)
    watch.add_argument("--cursor", default=None, help="explicit resume cursor")
    watch.add_argument("--cursor-file", type=Path, default=None, help="file to persist/resume cursor atomically")
    watch.add_argument(
        "--from-start",
        action="store_true",
        help="replay existing matching events when no cursor is present (default starts from current head)",
    )
    watch.add_argument("--poll-interval", type=float, default=1.0, help="poll interval in seconds")
    watch.add_argument("--limit", type=int, default=50, help="page size per poll")
    watch.add_argument("--max-events", type=int, default=None, help="stop after emitting N events")
    watch.add_argument("--timeout", type=float, default=None, help="stop after N seconds")
    watch.add_argument("--api-timeout", type=float, default=20.0, help="HTTP timeout per request")
    watch.add_argument("--admin-token", default=os.environ.get("CHATEVENT_ADMIN_TOKEN"))
    watch.add_argument("--username", dest="api_username", default=os.environ.get("CHATEVENT_API_USERNAME"))
    watch.add_argument(
        "--password-file",
        type=Path,
        default=Path(os.environ["CHATEVENT_API_PASSWORD_FILE"]).expanduser()
        if os.environ.get("CHATEVENT_API_PASSWORD_FILE")
        else None,
    )

    trig = subparsers.add_parser(
        "trigger",
        help="manage ChatEvent producers, delivery triggers, and multi-runtime wake dispatch",
    )
    trig_sub = trig.add_subparsers(dest="trigger_command", required=True)

    trig_list = trig_sub.add_parser("list", help="list registered triggers and linked producers")
    trig_list.add_argument("--db", type=Path, default=None)
    trig_list.add_argument("--status", default=None)
    trig_list.add_argument("--target-kind", default=None)

    trig_show = trig_sub.add_parser("show", help="show one trigger, producer, and script preview")
    trig_show.add_argument("id")
    trig_show.add_argument("--db", type=Path, default=None)

    trig_reg = trig_sub.add_parser("register", help="register a trigger and optional producer")
    trig_reg.add_argument("id")
    trig_reg.add_argument("--name", default=None)
    trig_reg.add_argument(
        "--target-kind",
        required=True,
        choices=("hermes", "codex", "antigravity", "claude", "gemini", "webhook", "command"),
    )
    trig_reg.add_argument("--target-json", required=True, help="JSON object for target.config")
    trig_reg.add_argument("--source", default=None)
    trig_reg.add_argument("--kind", default=None)
    trig_reg.add_argument("--view-id", default=None)
    trig_reg.add_argument("--filter-json", default=None)
    trig_reg.add_argument("--instructions", default="")
    trig_reg.add_argument("--deliver-only", action="store_true")
    trig_reg.add_argument("--producer-mode", choices=("poll", "stream"), default=None)
    trig_reg.add_argument("--script-file", type=Path, default=None)
    trig_reg.add_argument("--script-summary", default="")
    trig_reg.add_argument("--interval", type=int, default=60)
    trig_reg.add_argument("--timeout", type=int, default=20)
    trig_reg.add_argument("--cooldown", type=int, default=30)
    trig_reg.add_argument("--max-per-hour", type=int, default=30)
    trig_reg.add_argument("--once", action="store_true")
    trig_reg.add_argument("--activate", action="store_true", help="activate immediately without pending_approval")
    trig_reg.add_argument("--db", type=Path, default=None)

    trig_app = trig_sub.add_parser("approve", help="approve and activate a pending script trigger")
    trig_app.add_argument("id")
    trig_app.add_argument("--sha256", default=None)
    trig_app.add_argument("--db", type=Path, default=None)

    for sub_name in ("pause", "resume", "remove", "test"):
        p_sub = trig_sub.add_parser(sub_name)
        p_sub.add_argument("id")
        p_sub.add_argument("--db", type=Path, default=None)

    trig_dlv = trig_sub.add_parser("deliveries", help="list delivery receipts for a trigger")
    trig_dlv.add_argument("id")
    trig_dlv.add_argument("--limit", type=int, default=20)
    trig_dlv.add_argument("--db", type=Path, default=None)

    trig_tick = trig_sub.add_parser("tick", help="run one bounded producer + trigger evaluation pass")
    trig_tick.add_argument("--db", type=Path, default=None)

    trig_daemon = trig_sub.add_parser("daemon", help="run the lightweight ChatEvent trigger scheduler loop")
    trig_daemon.add_argument("--db", type=Path, default=None)
    trig_daemon.add_argument("--interval", type=float, default=2.0)

    trig_sec = trig_sub.add_parser("ensure-secret", help="ensure a 0600 shared HMAC wake secret exists")
    trig_sec.add_argument("--secret-ref", default="hermes-wake")

    trig_wake = trig_sub.add_parser("wake", help="dispatch one direct multi-runtime wake turn")
    trig_wake.add_argument(
        "--target-kind",
        required=True,
        choices=("hermes", "codex", "antigravity", "claude", "gemini", "webhook", "command"),
    )
    trig_wake.add_argument("--target-json", required=True, help="JSON object for target.config")
    trig_wake.add_argument("--prompt", default=None, help="Inline prompt text")
    trig_wake.add_argument("--prompt-file", type=Path, default=None, help="UTF-8 prompt file")
    trig_wake.add_argument("--name", default="manual-wake")
    trig_wake.add_argument("--source", default="chatevent.wake")
    trig_wake.add_argument("--kind", default="manual")
    trig_wake.add_argument("--raw-prompt", action="store_true", help="Send prompt verbatim without event envelope wrapper")
    trig_wake.add_argument("--db", type=Path, default=None)

    api = subparsers.add_parser("api", help="call a running ChatEvent REST API server")
    api_subparsers = api.add_subparsers(dest="api_command", required=True)
    api_common = argparse.ArgumentParser(add_help=False)
    api_common.add_argument(
        "--base-url",
        default=os.environ.get("CHATEVENT_API_URL", "http://127.0.0.1:8765"),
        help="ChatEvent API base URL (default: CHATEVENT_API_URL or http://127.0.0.1:8765)",
    )
    api_common.add_argument("--timeout", type=float, default=20.0)
    api_common.add_argument(
        "--admin-token",
        default=os.environ.get("CHATEVENT_ADMIN_TOKEN"),
        help="API token for account-scoped operations; can also use CHATEVENT_ADMIN_TOKEN",
    )
    api_common.add_argument(
        "--username",
        dest="api_username",
        default=os.environ.get("CHATEVENT_API_USERNAME"),
        help="username for password login when no API token is provided",
    )
    api_common.add_argument(
        "--password-file",
        type=Path,
        default=Path(os.environ["CHATEVENT_API_PASSWORD_FILE"]).expanduser()
        if os.environ.get("CHATEVENT_API_PASSWORD_FILE")
        else None,
        help="file containing the password for CLI username/password login",
    )

    api_subparsers.add_parser("health", parents=[api_common], help="GET /api/health")
    api_subparsers.add_parser("stats", parents=[api_common], help="GET /api/stats")
    api_subparsers.add_parser("platforms", parents=[api_common], help="GET /api/platforms")
    api_subparsers.add_parser("session", parents=[api_common], help="GET /api/session")
    api_subparsers.add_parser("users", parents=[api_common], help="GET /api/users")

    api_create_user = api_subparsers.add_parser(
        "create-user", parents=[api_common], help="POST /api/users"
    )
    api_create_user.add_argument("username")
    api_create_user.add_argument(
        "--new-password-file",
        type=Path,
        required=True,
        help="file containing the new user's initial password",
    )
    api_create_user.add_argument("--display-name", default=None)
    api_create_user.add_argument("--role", choices=("admin", "member"), default="member")

    api_create_token = api_subparsers.add_parser(
        "create-token",
        parents=[api_common],
        help="POST /api/me/token or /api/users/{id}/token",
    )
    api_create_token.add_argument("id", nargs="?", help="optional target user id")

    api_delete_user = api_subparsers.add_parser(
        "delete-user", parents=[api_common], help="DELETE /api/users/{id}"
    )
    api_delete_user.add_argument("id")

    api_schema = api_subparsers.add_parser(
        "schema", parents=[api_common], help="GET /api/schema/{kind}"
    )
    api_schema.add_argument("kind", choices=("event", "subscription"))

    api_subscriptions = api_subparsers.add_parser(
        "subscriptions", parents=[api_common], help="GET /api/subscriptions"
    )
    api_subscriptions.add_argument(
        "--enabled",
        choices=("true", "false"),
        default=None,
        help="optional enabled filter",
    )

    api_subscription = api_subparsers.add_parser(
        "subscription", parents=[api_common], help="GET /api/subscriptions/{id}"
    )
    api_subscription.add_argument("id")

    api_events = api_subparsers.add_parser(
        "events", parents=[api_common], help="GET /api/events"
    )
    api_events.add_argument("--source", default=None)
    api_events.add_argument("--kind", default=None)
    api_events.add_argument("--subscription-id", default=None)
    api_events.add_argument("--q", default=None, help="keyword query")
    api_events.add_argument("--since", default=None, help="consumer checkpoint timestamp")
    api_events.add_argument("--days", default=None, help="recent-day window")
    api_events.add_argument("--from", dest="from_", default=None, help="captured-at range start")
    api_events.add_argument("--to", default=None, help="captured-at range end")
    api_events.add_argument("--limit", type=int, default=100)

    api_query = api_subparsers.add_parser("query", parents=[api_common], help="GET /api/query")
    api_query.add_argument("--filter-file", type=Path)
    api_query.add_argument("--filter-json")
    api_query.add_argument("--view-id")
    api_query.add_argument("--source")
    api_query.add_argument("--kind")
    api_query.add_argument("--subscription-id")
    api_query.add_argument("--sort", choices=("asc", "desc"))
    api_query.add_argument("--cursor")
    api_query.add_argument("--limit", type=int, default=100)
    api_subparsers.add_parser("views", parents=[api_common], help="GET /api/views")
    api_view = api_subparsers.add_parser("view", parents=[api_common], help="GET /api/views/{id}")
    api_view.add_argument("id")
    api_save_view = api_subparsers.add_parser("save-view", parents=[api_common], help="POST /api/views")
    api_save_view.add_argument("file", type=Path)
    api_update_view = api_subparsers.add_parser("update-view", parents=[api_common], help="PUT /api/views/{id}")
    api_update_view.add_argument("id")
    api_update_view.add_argument("file", type=Path)
    api_delete_view = api_subparsers.add_parser("delete-view", parents=[api_common], help="DELETE /api/views/{id}")
    api_delete_view.add_argument("id")

    api_event = api_subparsers.add_parser(
        "event", parents=[api_common], help="GET /api/events/{dedupe_key}"
    )
    api_event.add_argument("dedupe_key")

    api_record = api_subparsers.add_parser(
        "record-json", parents=[api_common], help="POST /api/events"
    )
    api_record.add_argument("file", type=Path)

    api_save_subscription = api_subparsers.add_parser(
        "save-subscription", parents=[api_common], help="POST /api/subscriptions"
    )
    api_save_subscription.add_argument("file", type=Path)

    api_delete_subscription = api_subparsers.add_parser(
        "delete-subscription", parents=[api_common], help="DELETE /api/subscriptions/{id}"
    )
    api_delete_subscription.add_argument("id")

    capture = subparsers.add_parser("capture", help="run one bounded official capture pass")
    capture_subparsers = capture.add_subparsers(dest="capture_command", required=True)
    voice_backfill = capture_subparsers.add_parser(
        "voice-backfill",
        help="backfill Speakr/ChatVoice talk metadata through the read-only data API",
    )
    voice_backfill.add_argument(
        "--db",
        type=Path,
        default=None,
        help="SQLite path (default: $CHATARCH_HOME/chatevent/events.db or ~/.chatarch/chatevent/events.db)",
    )
    voice_backfill.add_argument(
        "--env-file",
        type=Path,
        default=None,
        help="env file containing CHATVOICE_BASE_URL and CHATVOICE_DATA_READ",
    )
    voice_backfill.add_argument("--base-url", default=None, help="ChatVoice service base URL")
    voice_backfill.add_argument(
        "--token-env",
        default="CHATVOICE_DATA_READ",
        help="environment variable containing the ChatVoice data API token",
    )
    voice_backfill.add_argument("--all", dest="all_talks", action="store_true")
    voice_backfill.add_argument("--limit", type=int, default=None)
    voice_backfill.add_argument("--timeout", type=float, default=10.0)
    voice_backfill.add_argument("--subscription-id", default="voice-default")

    voice_once = capture_subparsers.add_parser(
        "voice-once",
        help="capture one incremental Speakr/ChatVoice metadata poll",
    )
    voice_once.add_argument(
        "--db",
        type=Path,
        default=None,
        help="SQLite path (default: $CHATARCH_HOME/chatevent/events.db or ~/.chatarch/chatevent/events.db)",
    )
    voice_once.add_argument(
        "--env-file",
        type=Path,
        default=None,
        help="env file containing CHATVOICE_BASE_URL and CHATVOICE_DATA_READ",
    )
    voice_once.add_argument("--base-url", default=None, help="ChatVoice service base URL")
    voice_once.add_argument(
        "--token-env",
        default="CHATVOICE_DATA_READ",
        help="environment variable containing the ChatVoice data API token",
    )
    voice_once.add_argument("--since", default=None, help="updated_at cursor timestamp")
    voice_once.add_argument("--limit", type=int, default=None)
    voice_once.add_argument("--timeout", type=float, default=10.0)
    voice_once.add_argument("--subscription-id", default="voice-default")

    zulip = capture_subparsers.add_parser(
        "zulip-once",
        help="capture one Zulip official event-queue pass",
    )
    zulip.add_argument(
        "--db",
        type=Path,
        default=None,
        help="SQLite path (default: $CHATARCH_HOME/chatevent/events.db or ~/.chatarch/chatevent/events.db)",
    )
    zulip.add_argument(
        "--env-file",
        type=Path,
        default=_default_zulip_env_file(),
        help="Zulip env file managed by ChatEnv and containing ZULIP_SITE/BOT_EMAIL/BOT_API_KEY",
    )
    zulip.add_argument("--stream", default=None, help="Zulip stream name")
    zulip.add_argument("--topic", default=None, help="Zulip topic")
    zulip.add_argument(
        "--content",
        default=None,
        help="optional test message to emit before polling the event queue",
    )
    zulip.add_argument("--timeout", type=float, default=10.0)
    zulip.add_argument("--subscription-id", default="zulip-practice")

    discourse_backfill = capture_subparsers.add_parser(
        "discourse-topic-backfill", help="read bounded current Discourse topic and posts snapshot"
    )
    discourse_backfill.add_argument("--db", type=Path)
    discourse_backfill.add_argument("--base-url", required=True)
    discourse_backfill.add_argument("--topic-id", type=int, required=True)
    discourse_backfill.add_argument("--limit", type=int, default=50)
    discourse_backfill.add_argument("--timeout", type=float, default=10)
    discourse_backfill.add_argument("--subscription-id")
    discourse_backfill.add_argument("--api-key-env", default="DISCOURSE_API_KEY")
    discourse_backfill.add_argument("--api-username")

    watch_zulip_topic = capture_subparsers.add_parser(
        "watch-zulip-topic",
        help="create a temporary Zulip stream/topic watch subscription",
    )
    watch_zulip_topic.add_argument(
        "--db",
        type=Path,
        default=None,
        help="SQLite path (default: $CHATARCH_HOME/chatevent/events.db or ~/.chatarch/chatevent/events.db)",
    )
    watch_zulip_topic.add_argument("--stream", required=True, help="Zulip stream name")
    watch_zulip_topic.add_argument("--topic", required=True, help="Zulip topic")
    watch_zulip_topic.add_argument("--assignment-id", required=True, help="owning assignment id")
    watch_zulip_topic.add_argument(
        "--interval-seconds",
        type=int,
        required=True,
        help="recommended polling interval while the watch is hot",
    )
    watch_zulip_topic.add_argument(
        "--expires-at",
        default=None,
        help="watch expiry timestamp with timezone, for example 2026-08-26T12:30:00Z",
    )
    watch_zulip_topic.add_argument(
        "--ttl-seconds",
        type=int,
        default=None,
        help="expiry duration from now; used when --expires-at is omitted",
    )
    watch_zulip_topic.add_argument(
        "--hot-until",
        default=None,
        help="timestamp until which the short interval should be used",
    )
    watch_zulip_topic.add_argument("--reason", required=True, help="why the watch exists")
    watch_zulip_topic.add_argument("--subscription-id", default=None)

    subscription_once = capture_subparsers.add_parser(
        "subscription-once",
        help="run one capture pass for a saved subscription",
    )
    subscription_once.add_argument(
        "--db",
        type=Path,
        default=None,
        help="SQLite path (default: $CHATARCH_HOME/chatevent/events.db or ~/.chatarch/chatevent/events.db)",
    )
    subscription_once.add_argument(
        "--env-file",
        type=Path,
        default=_default_zulip_env_file(),
        help="platform env file for the saved subscription",
    )
    subscription_once.add_argument("--subscription-id", required=True)
    subscription_once.add_argument("--limit", type=int, default=50)
    subscription_once.add_argument("--timeout", type=float, default=10.0)

    x_status = capture_subparsers.add_parser(
        "x-status",
        help="capture one public X status URL through the web/oEmbed path",
    )
    x_status.add_argument(
        "--db",
        type=Path,
        default=None,
        help="SQLite path (default: $CHATARCH_HOME/chatevent/events.db or ~/.chatarch/chatevent/events.db)",
    )
    x_status.add_argument("--url", required=True, help="public X/Twitter status URL")
    x_status.add_argument("--timeout", type=float, default=15.0)
    x_status.add_argument("--subscription-id", default=None)
    x_status.add_argument(
        "--proxy-env-file",
        type=Path,
        default=None,
        help="optional env file containing proxy variables for this capture pass",
    )

    x_user = capture_subparsers.add_parser(
        "x-user",
        help="capture recent public posts from one X user page",
    )
    x_user.add_argument(
        "--db",
        type=Path,
        default=None,
        help="SQLite path (default: $CHATARCH_HOME/chatevent/events.db or ~/.chatarch/chatevent/events.db)",
    )
    x_user.add_argument("--handle", required=True, help="X handle without @")
    x_user.add_argument("--limit", type=int, default=5, help="maximum recent status URLs to capture")
    x_user.add_argument("--days", type=int, default=None, help="only store posts newer than this many days")
    x_user.add_argument("--timeout", type=float, default=15.0)
    x_user.add_argument("--subscription-id", default=None)
    x_user.add_argument(
        "--proxy-env-file",
        type=Path,
        default=None,
        help="optional env file containing proxy variables for this capture pass",
    )
    return parser


def _print_json(value: object) -> None:
    print(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True))


def _optional_bool(value: str | None) -> bool | None:
    if value is None:
        return None
    return value == "true"


def _read_secret_file(path: Path | None) -> str | None:
    if path is None:
        return None
    return path.expanduser().read_text(encoding="utf-8").strip()


def _parse_cli_datetime(value: str | None) -> datetime | None:
    if value is None:
        return None
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise SystemExit(f"timestamp must include timezone information: {value}")
    return parsed


def _handle_api_command(args: argparse.Namespace) -> None:
    from .client import ChatEventApiClient, ChatEventApiError

    client = ChatEventApiClient(
        base_url=args.base_url,
        timeout=args.timeout,
        admin_token=args.admin_token,
        username=args.api_username,
        password=_read_secret_file(args.password_file),
    )
    try:
        if args.api_command == "health":
            result = client.health()
        elif args.api_command == "stats":
            result = client.stats()
        elif args.api_command == "platforms":
            result = client.platforms()
        elif args.api_command == "session":
            result = client.session()
        elif args.api_command == "users":
            result = client.list_users()
        elif args.api_command == "create-user":
            result = client.create_user(
                username=args.username,
                display_name=args.display_name,
                role=args.role,
                password=_read_secret_file(args.new_password_file),
            )
        elif args.api_command == "create-token":
            result = client.create_user_token(args.id) if args.id else client.create_my_token()
        elif args.api_command == "delete-user":
            result = client.delete_user(args.id)
        elif args.api_command == "schema":
            result = client.schema(args.kind)
        elif args.api_command == "subscriptions":
            result = client.list_subscriptions(enabled=_optional_bool(args.enabled))
        elif args.api_command == "subscription":
            result = client.get_subscription(args.id)
        elif args.api_command == "events":
            result = client.list_events(
                source=args.source,
                kind=args.kind,
                subscription_id=args.subscription_id,
                q=args.q,
                since=args.since,
                days=args.days,
                from_=args.from_,
                to=args.to,
                limit=args.limit,
            )
        elif args.api_command == "query":
            if args.filter_file and args.filter_json:
                raise SystemExit("use --filter-file or --filter-json")
            expression = json.loads(args.filter_file.read_text(encoding="utf-8")) if args.filter_file else (json.loads(args.filter_json) if args.filter_json else None)
            result = client.query_events(
                filter=expression, view_id=args.view_id, source=args.source,
                kind=args.kind, subscription_id=args.subscription_id,
                sort=args.sort, cursor=args.cursor, limit=args.limit,
            )
        elif args.api_command == "views":
            result = client.list_views()
        elif args.api_command == "view":
            result = client.get_view(args.id)
        elif args.api_command == "save-view":
            result = client.save_view(json.loads(args.file.read_text(encoding="utf-8")))
        elif args.api_command == "update-view":
            result = client.update_view(args.id, json.loads(args.file.read_text(encoding="utf-8")))
        elif args.api_command == "delete-view":
            result = client.delete_view(args.id)
        elif args.api_command == "event":
            result = client.get_event(args.dedupe_key)
        elif args.api_command == "record-json":
            result = client.record_json(args.file)
        elif args.api_command == "save-subscription":
            result = client.save_subscription(args.file)
        elif args.api_command == "delete-subscription":
            result = client.delete_subscription(args.id)
        else:  # pragma: no cover - argparse prevents this branch
            raise SystemExit(f"unsupported api command: {args.api_command}")
    except ChatEventApiError as error:
        raise SystemExit(str(error)) from error
    _print_json(result)


def main(argv: Sequence[str] | None = None) -> None:
    args = build_parser().parse_args(argv)
    if args.tree:
        print(TREE)
        return
    if args.tree_brief:
        print(TREE_BRIEF)
        return
    if args.command is None:
        build_parser().print_help()
        return
    if args.command == "paths":
        from .state import state_paths

        payload = state_paths(create=True).as_dict()
        if args.json:
            _print_json(payload)
        else:
            for key, value in payload.items():
                print(f"{key}: {value}")
        return
    if args.command == "community":
        from .community_service import run, status
        if args.community_command == "serve":
            run(args.config)
        elif args.community_command == "worker":
            from .community_remote import run_worker
            run_worker(args.config)
        else:
            _print_json(status(args.config))
        return
    if args.command == "serve":
        try:
            import uvicorn
        except ImportError as error:
            raise SystemExit(
                "Web dependencies are missing. Install with: pip install 'chatevent[serve]'"
            ) from error

        from .server import create_app
        from .state import default_database_path

        db_path = args.db or default_database_path()
        print(f"ChatEvent Observatory: http://{args.host}:{args.port}")
        print(f"Event database: {db_path}")
        uvicorn.run(create_app(db_path=db_path), host=args.host, port=args.port)
        return
    if args.command == "schema":
        from .model import ChatEvent
        from .subscription import Subscription

        if args.kind == "event":
            _print_json(ChatEvent.model_json_schema())
        else:
            _print_json(Subscription.model_json_schema())
        return
    if args.command == "platforms":
        from .catalog import list_platform_specs

        specs = list(list_platform_specs())
        if args.json:
            _print_json(
                {
                    "items": [spec.model_dump(mode="json") for spec in specs],
                    "count": len(specs),
                }
            )
        else:
            for spec in specs:
                actions = ", ".join(action.kind for action in spec.actions)
                modes = ", ".join(mode.value for mode in spec.primary_acquisition_modes)
                print(f"{spec.id}\t{modes}\t{actions}")
        return
    if args.command == "record-json":
        from .model import ChatEvent
        from .server import EventWriteResult
        from .state import default_database_path
        from .store import EventStore

        event = ChatEvent.model_validate_json(args.file.read_text(encoding="utf-8"))
        store = EventStore(args.db or default_database_path())
        stored, created = store.record_event(event)
        _print_json(
            EventWriteResult(
                created=created,
                dedupe_key=stored.dedupe_key,
                seen_count=stored.seen_count,
            ).model_dump(mode="json")
        )
        return
    if args.command == "emit":
        from .client import ChatEventApiClient, ChatEventApiError
        from .model import CaptureMode
        from .state import default_database_path
        from .store import EventStore
        from .stream import build_custom_event, emit_event_lines

        if args.base_url:
            client = ChatEventApiClient(
                base_url=args.base_url,
                timeout=args.timeout,
                admin_token=args.admin_token,
                username=args.api_username,
                password=_read_secret_file(args.password_file),
            )

            def _sink(ev):
                return client.record_event(ev.to_dict())
        else:
            store = EventStore(args.db or default_database_path())

            def _sink(ev):
                stored, created = store.record_event(ev)
                return {
                    "created": created,
                    "dedupe_key": stored.dedupe_key,
                    "seen_count": stored.seen_count,
                    "sequence": stored.sequence,
                }

        try:
            if args.stdin:
                mode = args.capture_mode if args.capture_mode != "script" else CaptureMode.STREAM
                results = emit_event_lines(
                    sys.stdin,
                    sink=_sink,
                    default_source=args.source,
                    default_capture_mode=mode,
                    default_subscription_id=args.subscription_id,
                    default_instance=args.instance,
                    default_tags=args.tags,
                )
                for row in results:
                    print(json.dumps(row, ensure_ascii=False), flush=True)
                return

            if not args.kind:
                raise SystemExit("emit requires --kind (or pass --stdin for NDJSON input)")
            payload = json.loads(args.payload_json) if args.payload_json else {}
            if not isinstance(payload, dict):
                raise SystemExit("--payload-json must be a JSON object")
            if args.summary is not None and "summary" not in payload:
                payload["summary"] = args.summary
            metadata = json.loads(args.metadata_json) if args.metadata_json else {}
            if not isinstance(metadata, dict):
                raise SystemExit("--metadata-json must be a JSON object")
            event = build_custom_event(
                kind=args.kind,
                source=args.source,
                event_id=args.event_id,
                dedupe_seed=args.dedupe_seed,
                capture_mode=args.capture_mode,
                instance=args.instance,
                subscription_id=args.subscription_id,
                target=args.target,
                conversation_id=args.conversation_id,
                subject_id=args.subject_id,
                subject_type=args.subject_type,
                actor_id=args.actor_id,
                actor_display=args.actor_display,
                actor_role=args.actor_role,
                url=args.url,
                payload=payload,
                metadata=metadata,
                tags=args.tags,
            )
            _print_json(_sink(event))
        except (ValueError, json.JSONDecodeError, ChatEventApiError) as error:
            raise SystemExit(str(error)) from error
        return
    if args.command == "watch":
        from .client import ChatEventApiClient, ChatEventApiError
        from .state import default_database_path
        from .store import EventStore
        from .stream import iter_api_watch_events, iter_local_watch_events

        if args.filter_file and args.filter_json:
            raise SystemExit("use --filter-file or --filter-json, not both")
        try:
            filter_expr = (
                json.loads(args.filter_file.read_text(encoding="utf-8"))
                if args.filter_file
                else (json.loads(args.filter_json) if args.filter_json else None)
            )
        except (OSError, json.JSONDecodeError) as error:
            raise SystemExit(str(error)) from error

        def _ready(cur: str | None) -> None:
            print(f"CHATEVENT_WATCH_READY cursor={cur or ''}", file=sys.stderr, flush=True)

        try:
            if args.base_url:
                client = ChatEventApiClient(
                    base_url=args.base_url,
                    timeout=args.api_timeout,
                    admin_token=args.admin_token,
                    username=args.api_username,
                    password=_read_secret_file(args.password_file),
                )
                stream_iter = iter_api_watch_events(
                    client,
                    filter_expr=filter_expr,
                    view_id=args.view_id,
                    source=args.source,
                    kind=args.kind,
                    subscription_id=args.subscription_id,
                    cursor=args.cursor,
                    cursor_file=args.cursor_file,
                    from_now=not args.from_start,
                    poll_interval=args.poll_interval,
                    limit=args.limit,
                    max_events=args.max_events,
                    timeout=args.timeout,
                    on_ready=_ready,
                )
            else:
                store = EventStore(args.db or default_database_path())
                stream_iter = iter_local_watch_events(
                    store,
                    filter_expr=filter_expr,
                    view_id=args.view_id,
                    source=args.source,
                    kind=args.kind,
                    subscription_id=args.subscription_id,
                    cursor=args.cursor,
                    cursor_file=args.cursor_file,
                    from_now=not args.from_start,
                    poll_interval=args.poll_interval,
                    limit=args.limit,
                    max_events=args.max_events,
                    timeout=args.timeout,
                    on_ready=_ready,
                )
            for item in stream_iter:
                print(json.dumps(item, ensure_ascii=False), flush=True)
        except KeyboardInterrupt:
            return
        except (ValueError, ChatEventApiError) as error:
            raise SystemExit(str(error)) from error
        return
    if args.command == "api":
        _handle_api_command(args)
        return
    if args.command == "capture" and args.capture_command == "voice-backfill":
        from .capture import capture_voice_backfill
        from .state import default_database_path

        summary = capture_voice_backfill(
            db_path=args.db or default_database_path(),
            env_file=args.env_file,
            base_url=args.base_url,
            token_env=args.token_env,
            all_talks=args.all_talks,
            limit=args.limit,
            timeout_seconds=args.timeout,
            subscription_id=args.subscription_id,
        )
        _print_json(summary.to_dict())
        return
    if args.command == "capture" and args.capture_command == "voice-once":
        from .capture import capture_voice_once
        from .state import default_database_path

        summary = capture_voice_once(
            db_path=args.db or default_database_path(),
            env_file=args.env_file,
            base_url=args.base_url,
            token_env=args.token_env,
            since=args.since,
            limit=args.limit,
            timeout_seconds=args.timeout,
            subscription_id=args.subscription_id,
        )
        _print_json(summary.to_dict())
        return
    if args.command == "capture" and args.capture_command == "zulip-once":
        from .capture import capture_zulip_once
        from .state import default_database_path

        summary = capture_zulip_once(
            db_path=args.db or default_database_path(),
            env_file=args.env_file,
            stream=args.stream,
            topic=args.topic,
            content=args.content,
            timeout_seconds=args.timeout,
            subscription_id=args.subscription_id,
        )
        _print_json(summary.to_dict())
        return
    if args.command == "capture" and args.capture_command == "discourse-topic-backfill":
        from .capture import capture_discourse_topic_backfill
        from .state import default_database_path

        summary = capture_discourse_topic_backfill(
            db_path=args.db or default_database_path(), base_url=args.base_url,
            topic_id=args.topic_id, limit=args.limit, timeout_seconds=args.timeout,
            subscription_id=args.subscription_id, api_key_env=args.api_key_env,
            api_username=args.api_username,
        )
        _print_json(summary.to_dict())
        return
    if args.command == "capture" and args.capture_command == "watch-zulip-topic":
        from .capture import create_temporary_zulip_topic_watch
        from .state import default_database_path

        subscription = create_temporary_zulip_topic_watch(
            db_path=args.db or default_database_path(),
            stream=args.stream,
            topic=args.topic,
            assignment_id=args.assignment_id,
            interval_seconds=args.interval_seconds,
            expires_at=_parse_cli_datetime(args.expires_at),
            ttl_seconds=args.ttl_seconds,
            hot_until=_parse_cli_datetime(args.hot_until),
            reason=args.reason,
            subscription_id=args.subscription_id,
        )
        _print_json(subscription.model_dump(mode="json"))
        return
    if args.command == "capture" and args.capture_command == "subscription-once":
        from .capture import capture_subscription_once
        from .state import default_database_path

        summary = capture_subscription_once(
            db_path=args.db or default_database_path(),
            env_file=args.env_file,
            subscription_id=args.subscription_id,
            limit=args.limit,
            timeout_seconds=args.timeout,
        )
        _print_json(summary.to_dict())
        return
    if args.command == "capture" and args.capture_command == "x-status":
        from .capture import capture_x_status_once
        from .state import default_database_path

        summary = capture_x_status_once(
            db_path=args.db or default_database_path(),
            url=args.url,
            timeout_seconds=args.timeout,
            subscription_id=args.subscription_id,
            proxy_env_file=args.proxy_env_file,
        )
        _print_json(summary.to_dict())
        return
    if args.command == "capture" and args.capture_command == "x-user":
        from .capture import capture_x_user_once
        from .state import default_database_path

        summary = capture_x_user_once(
            db_path=args.db or default_database_path(),
            handle=args.handle,
            limit=args.limit,
            days=args.days,
            timeout_seconds=args.timeout,
            subscription_id=args.subscription_id,
            proxy_env_file=args.proxy_env_file,
        )
        _print_json(summary.to_dict())
        return
    if args.command == "trigger":
        from .state import default_database_path
        from .store import EventStore
        from .triggers import (
            TriggerEngine,
            TriggerLimitsSpec,
            TriggerMatchSpec,
            TriggerStore,
            WakeTargetSpec,
            ensure_wake_secret,
            wake_secret_path,
        )

        subcmd = args.trigger_command
        if subcmd == "ensure-secret":
            ensure_wake_secret(args.secret_ref, create=True)
            spath = wake_secret_path(args.secret_ref)
            _print_json({"ok": True, "secret_ref": args.secret_ref, "path": str(spath), "configured": True})
            return

        tstore = TriggerStore(EventStore(args.db or default_database_path()))
        engine = TriggerEngine(tstore)

        if subcmd == "list":
            items = []
            for item in tstore.list_triggers(status=args.status, target_kind=args.target_kind):
                prod = tstore.get_producer(item.producer_id) if item.producer_id else None
                items.append(
                    {
                        "trigger": item.model_dump(mode="json"),
                        "producer": prod.model_dump(mode="json") if prod else None,
                    }
                )
            _print_json({"items": items, "count": len(items)})
            return
        if subcmd == "show":
            trig = tstore.get_trigger(args.id)
            if trig is None:
                raise SystemExit(f"trigger not found: {args.id}")
            prod = tstore.get_producer(trig.producer_id) if trig.producer_id else None
            _print_json(
                {
                    "trigger": trig.model_dump(mode="json"),
                    "producer": prod.model_dump(mode="json") if prod else None,
                    "script_preview": tstore.read_producer_script_preview(prod.script_name) if prod else None,
                }
            )
            return
        if subcmd == "register":
            target_cfg = json.loads(args.target_json)
            filter_dict = json.loads(args.filter_json) if args.filter_json else None
            script_content = None
            script_ext = ".py"
            if args.script_file is not None:
                script_content = args.script_file.read_text(encoding="utf-8")
                script_ext = args.script_file.suffix or ".py"
            trig, prod = tstore.register_watch_bundle(
                trigger_id=args.id,
                name=args.name or args.id,
                target=WakeTargetSpec(kind=args.target_kind, config=target_cfg),
                match=TriggerMatchSpec(
                    source=args.source,
                    kind=args.kind,
                    view_id=args.view_id,
                    filter=filter_dict,
                ),
                instructions=args.instructions,
                deliver_only=bool(args.deliver_only),
                limits=TriggerLimitsSpec(
                    cooldown_seconds=args.cooldown,
                    max_triggers_per_hour=args.max_per_hour,
                    once=bool(args.once),
                ),
                producer_mode=args.producer_mode,
                script_content=script_content,
                script_extension=script_ext,
                script_summary=args.script_summary,
                interval_seconds=args.interval,
                timeout_seconds=args.timeout,
                require_approval=False if args.activate else None,
            )
            _print_json(
                {
                    "trigger": trig.model_dump(mode="json"),
                    "producer": prod.model_dump(mode="json") if prod else None,
                }
            )
            return
        if subcmd == "approve":
            ok, msg, trig, prod = tstore.approve_trigger(args.id, expected_sha256=args.sha256, approved_by="cli")
            if not ok:
                raise SystemExit(msg)
            _print_json(
                {
                    "ok": True,
                    "message": msg,
                    "trigger": trig.model_dump(mode="json") if trig else None,
                    "producer": prod.model_dump(mode="json") if prod else None,
                }
            )
            return
        if subcmd == "pause":
            ok, msg, trig = tstore.set_trigger_status(args.id, "paused")
            if not ok:
                raise SystemExit(msg)
            _print_json({"ok": True, "message": msg, "trigger": trig.model_dump(mode="json") if trig else None})
            return
        if subcmd == "resume":
            ok, msg, trig = tstore.set_trigger_status(args.id, "active")
            if not ok:
                raise SystemExit(msg)
            _print_json({"ok": True, "message": msg, "trigger": trig.model_dump(mode="json") if trig else None})
            return
        if subcmd == "remove":
            deleted = tstore.delete_trigger(args.id, delete_linked_producer=True)
            if not deleted:
                raise SystemExit(f"trigger not found: {args.id}")
            _print_json({"deleted": True, "id": args.id})
            return
        if subcmd == "test":
            res = engine.test_trigger_once(args.id)
            _print_json(res)
            if not res.get("ok"):
                raise SystemExit(1)
            return
        if subcmd == "deliveries":
            rows = tstore.list_deliveries(args.id, limit=args.limit)
            _print_json({"items": rows, "count": len(rows)})
            return
        if subcmd == "tick":
            _print_json(engine.tick_once())
            return
        if subcmd == "daemon":
            engine.run_daemon(poll_interval=args.interval)
            return
        if subcmd == "wake":
            from .model import CaptureMode, ChatEvent, utc_now
            from .store import StoredEvent
            from .triggers import TriggerSpec, dispatch_wake_target

            if args.prompt_file is not None:
                prompt_text = args.prompt_file.read_text(encoding="utf-8").strip()
            elif args.prompt is not None:
                prompt_text = args.prompt.strip()
            else:
                raise SystemExit("provide --prompt or --prompt-file")
            if not prompt_text:
                raise SystemExit("prompt must be non-empty")

            target_cfg = json.loads(args.target_json)
            trig = TriggerSpec(
                id="manual-wake",
                name=args.name or "manual-wake",
                target=WakeTargetSpec(kind=args.target_kind, config=target_cfg),
                instructions=prompt_text,
                prompt_template="{instructions}" if args.raw_prompt else "",
            )
            now_ts = utc_now()
            ev = ChatEvent(
                id=f"wake-{int(now_ts.timestamp())}",
                source=args.source,
                kind=args.kind,
                occurred_at=now_ts,
                capture_mode=CaptureMode.WEBHOOK,
                payload={"summary": args.name or "manual-wake"},
            )
            dedupe_val = ev.dedupe_key() if callable(ev.dedupe_key) else ev.dedupe_key
            stored = StoredEvent(
                event=ev,
                dedupe_key=dedupe_val,
                sequence=0,
                first_captured_at=now_ts.isoformat(),
                last_captured_at=now_ts.isoformat(),
                seen_count=1,
            )
            receipt = dispatch_wake_target(trig, stored, tstore=tstore)
            _print_json({"ok": True, "target_kind": args.target_kind, "receipt": receipt})
            return
    raise SystemExit(f"unsupported command: {args.command}")
