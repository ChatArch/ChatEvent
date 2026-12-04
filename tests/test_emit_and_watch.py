from __future__ import annotations

import contextlib
import io
import json
import threading
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi.testclient import TestClient

from chatevent import (
    CaptureMode,
    EventStore,
    SavedView,
    build_custom_event,
    iter_local_watch_events,
)
from chatevent.cli import main
from chatevent.server import create_app


def test_emit_cli_single_and_dedupe_seed() -> None:
    with TemporaryDirectory() as tmp:
        db = Path(tmp) / "events.db"
        out1 = io.StringIO()
        with contextlib.redirect_stdout(out1):
            main(
                [
                    "emit",
                    "--db",
                    str(db),
                    "--source",
                    "github",
                    "--kind",
                    "pull_request.opened",
                    "--dedupe-seed",
                    "ChatArch/hermes-agent#75",
                    "--target",
                    "pull_request:ChatArch/hermes-agent#75",
                    "--summary",
                    "PR #75 opened",
                    "--payload-json",
                    '{"number": 75}',
                    "--tag",
                    "hermes",
                ]
            )
        r1 = json.loads(out1.getvalue())
        assert r1["created"] is True
        assert r1["seen_count"] == 1

        out2 = io.StringIO()
        with contextlib.redirect_stdout(out2):
            main(
                [
                    "emit",
                    "--db",
                    str(db),
                    "--source",
                    "github",
                    "--kind",
                    "pull_request.opened",
                    "--dedupe-seed",
                    "ChatArch/hermes-agent#75",
                    "--payload-json",
                    '{"number": 75}',
                ]
            )
        r2 = json.loads(out2.getvalue())
        assert r2["created"] is False
        assert r2["seen_count"] == 2
        assert r2["dedupe_key"] == r1["dedupe_key"]

        store = EventStore(db)
        stored = store.get_event(r1["dedupe_key"])
        assert stored is not None
        assert stored.event.capture_mode == CaptureMode.SCRIPT
        assert stored.event.payload["summary"] == "PR #75 opened"
        assert stored.event.payload["number"] == 75
        assert stored.event.tags == ["hermes"]


def test_emit_cli_stdin_ndjson_ignores_blanks_and_silent() -> None:
    with TemporaryDirectory() as tmp:
        db = Path(tmp) / "events.db"
        stream_in = io.StringIO(
            "\n"
            "[SILENT]\n"
            '{"kind":"ci.failed","id":"run-1","summary":"CI failed on main","payload":{"run_id":123}}\n'
            '{"kind":"ci.passed","source":"github","id":"run-2","tags":["ci"]}\n'
        )
        out = io.StringIO()
        with patch("sys.stdin", stream_in), contextlib.redirect_stdout(out):
            main(["emit", "--db", str(db), "--stdin", "--source", "ci-bot"])
        rows = [json.loads(line) for line in out.getvalue().splitlines() if line.strip()]
        assert len(rows) == 2
        assert all(r["created"] is True for r in rows)

        store = EventStore(db)
        page = store.query_events(sort="asc", limit=10)
        assert page.count == 2
        assert page.items[0].event.source == "ci-bot"
        assert page.items[0].event.capture_mode == CaptureMode.STREAM
        assert page.items[0].event.payload["summary"] == "CI failed on main"
        assert page.items[1].event.source == "github"


def test_watch_local_cursor_resume_and_from_now() -> None:
    with TemporaryDirectory() as tmp:
        db = Path(tmp) / "events.db"
        cursor_file = Path(tmp) / "watch.cursor"
        store = EventStore(db)
        store.record_event(build_custom_event(kind="deploy.done", source="ops", event_id="e1"))
        store.record_event(build_custom_event(kind="deploy.failed", source="ops", event_id="e2"))

        # First run from start with filter: receives e2 only and persists cursor.
        first_batch = list(
            iter_local_watch_events(
                store,
                source="ops",
                kind="deploy.failed",
                cursor_file=cursor_file,
                from_now=False,
                max_events=1,
                timeout=2.0,
                poll_interval=0.05,
            )
        )
        assert len(first_batch) == 1
        assert first_batch[0]["event"]["id"] == "e2"
        assert cursor_file.exists()

        # Emit a third event while watcher is stopped, then resume from cursor_file.
        store.record_event(build_custom_event(kind="deploy.failed", source="ops", event_id="e3"))
        resumed = list(
            iter_local_watch_events(
                store,
                source="ops",
                kind="deploy.failed",
                cursor_file=cursor_file,
                from_now=False,
                max_events=1,
                timeout=2.0,
                poll_interval=0.05,
            )
        )
        assert len(resumed) == 1
        assert resumed[0]["event"]["id"] == "e3"

        # Verify from_now skips existing history and picks up newly emitted event.
        ready_flag = threading.Event()

        def _emit_later() -> None:
            ready_flag.wait(timeout=2.0)
            time.sleep(0.05)
            store.record_event(build_custom_event(kind="deploy.failed", source="ops", event_id="e4"))

        writer = threading.Thread(target=_emit_later, daemon=True)
        writer.start()
        live = list(
            iter_local_watch_events(
                store,
                source="ops",
                kind="deploy.failed",
                from_now=True,
                max_events=1,
                timeout=3.0,
                poll_interval=0.05,
                on_ready=lambda _cur: ready_flag.set(),
            )
        )
        writer.join(timeout=2.0)
        assert len(live) == 1
        assert live[0]["event"]["id"] == "e4"


def test_watch_cli_with_saved_view_and_filter() -> None:
    with TemporaryDirectory() as tmp:
        db = Path(tmp) / "events.db"
        store = EventStore(db)
        store.save_view(
            SavedView(
                id="gh-prs",
                owner_user_id="admin",
                name="GitHub PRs",
                filter={"field": "source", "op": "eq", "value": "github"},
                sort="asc",
            )
        )
        store.record_event(build_custom_event(kind="note.added", source="local", event_id="n1"))
        store.record_event(build_custom_event(kind="pr.opened", source="github", event_id="p1"))

        out = io.StringIO()
        err = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            main(
                [
                    "watch",
                    "--db",
                    str(db),
                    "--view-id",
                    "gh-prs",
                    "--from-start",
                    "--max-events",
                    "1",
                    "--timeout",
                    "2",
                    "--poll-interval",
                    "0.05",
                ]
            )
        assert "CHATEVENT_WATCH_READY" in err.getvalue()
        lines = [json.loads(line) for line in out.getvalue().splitlines() if line.strip()]
        assert len(lines) == 1
        assert lines[0]["event"]["id"] == "p1"


def test_sse_api_stream_filters_and_resumes() -> None:
    with TemporaryDirectory() as tmp:
        db = Path(tmp) / "events.db"
        store = EventStore(db)
        store.record_event(build_custom_event(kind="pr.opened", source="github", event_id="s1"))
        store.record_event(build_custom_event(kind="pr.merged", source="github", event_id="s2"))

        app = create_app(db_path=db)
        client = TestClient(app)
        with client.stream(
            "GET",
            "/api/stream",
            params={"source": "github", "max_events": 1, "timeout": 3, "poll_interval": 0.05},
        ) as resp:
            assert resp.status_code == 200
            assert "text/event-stream" in resp.headers["content-type"]
            body = "".join(resp.iter_text())

        assert "event: ready" in body
        assert "event: chatevent" in body
        frames = [block for block in body.strip().split("\n\n") if "event: chatevent" in block]
        assert len(frames) == 1
        data_line = next(line for line in frames[0].splitlines() if line.startswith("data: "))
        id_line = next(line for line in frames[0].splitlines() if line.startswith("id: "))
        first = json.loads(data_line.removeprefix("data: "))
        assert first["event"]["id"] == "s1"
        resume_cursor = id_line.removeprefix("id: ").strip()

        # Resume via Last-Event-ID and receive only s2.
        with client.stream(
            "GET",
            "/api/stream",
            params={"source": "github", "max_events": 1, "timeout": 3, "poll_interval": 0.05},
            headers={"Last-Event-ID": resume_cursor},
        ) as resp2:
            assert resp2.status_code == 200
            body2 = "".join(resp2.iter_text())
        frames2 = [block for block in body2.strip().split("\n\n") if "event: chatevent" in block]
        assert len(frames2) == 1
        data_line2 = next(line for line in frames2[0].splitlines() if line.startswith("data: "))
        second = json.loads(data_line2.removeprefix("data: "))
        assert second["event"]["id"] == "s2"


def test_cli_tree_includes_emit_and_watch() -> None:
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        main(["--tree"])
    tree = out.getvalue()
    assert "emit" in tree
    assert "watch" in tree
    assert "--cursor-file" in tree
    assert "--stdin" in tree
