"""Tests for ChatEvent Producer contract, Trigger engine, multi-runtime targets, and HMAC wake auth."""

from __future__ import annotations

import contextlib
import io
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from fastapi.testclient import TestClient

from chatevent.auth import UserRecord, generate_arch_token, token_digest
from chatevent.cli import main
from chatevent.server import create_app
from chatevent.store import EventStore
from chatevent.stream import build_custom_event
from chatevent.triggers import (
    NonceReplayCache,
    TriggerEngine,
    TriggerLimitsSpec,
    TriggerMatchSpec,
    TriggerStore,
    WakeTargetSpec,
    ensure_wake_secret,
    sign_wake_payload,
    verify_wake_request,
)


def test_wake_hmac_signing_skew_tamper_and_replay_protection() -> None:
    secret = "a" * 64
    body = b'{"trigger_id":"demo","prompt":"hello"}'
    cache = NonceReplayCache(ttl_seconds=600)
    now = 1_796_300_000

    headers = sign_wake_payload(secret, body, timestamp=now, nonce="nonce1234567890abcdef")

    # 1. Valid fresh signed request succeeds.
    ok, code, reason = verify_wake_request(secret, body, headers, replay_cache=cache, now=now)
    assert (ok, code, reason) == (True, 200, "ok")

    # 2. Exact replay within window rejected with 409.
    ok2, code2, reason2 = verify_wake_request(secret, body, headers, replay_cache=cache, now=now + 1)
    assert (ok2, code2, reason2) == (False, 409, "replay_detected")

    # 3. Missing headers -> 401.
    assert verify_wake_request(secret, body, {}, now=now) == (False, 401, "missing_signature_headers")

    # 4. Tampered body -> 401.
    fresh_headers = sign_wake_payload(secret, body, timestamp=now, nonce="nonce_fresh_abcdef1234")
    assert verify_wake_request(secret, body + b" ", fresh_headers, now=now) == (False, 401, "invalid_signature")

    # 5. Wrong secret -> 401.
    assert verify_wake_request("b" * 64, body, fresh_headers, now=now) == (False, 401, "invalid_signature")

    # 6. Expired timestamp (>300s skew) -> 401.
    old_headers = sign_wake_payload(secret, body, timestamp=now - 400, nonce="nonce_old_abcdef123456")
    assert verify_wake_request(secret, body, old_headers, now=now) == (False, 401, "expired_timestamp")

    # 7. Oversized body -> 413.
    assert verify_wake_request(secret, b"x" * 300_000, fresh_headers, now=now) == (False, 413, "payload_too_large")


def test_producer_approval_sha256_and_signed_hermes_wake_preserving_thread() -> None:
    received: list[dict[str, Any]] = []

    with TemporaryDirectory() as tmp:
        chatarch_home = Path(tmp) / "chatarch"
        secret = ensure_wake_secret("hermes-wake", chatarch_home=chatarch_home, create=True)
        replay_cache = NonceReplayCache()

        class FakeHermesWakeHandler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:  # noqa: N802
                length = int(self.headers.get("Content-Length", "0"))
                raw = self.rfile.read(length)
                ok, status, reason = verify_wake_request(
                    secret,
                    raw,
                    dict(self.headers.items()),
                    replay_cache=replay_cache,
                )
                if not ok:
                    self.send_response(status)
                    self.end_headers()
                    self.wfile.write(json.dumps({"ok": False, "error": reason}).encode("utf-8"))
                    return
                received.append(json.loads(raw.decode("utf-8")))
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(b'{"ok": true, "admitted": true}')

            def log_message(self, *_args: Any) -> None:
                return

        server = HTTPServer(("127.0.0.1", 0), FakeHermesWakeHandler)
        port = server.server_port
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()

        try:
            estore = EventStore(chatarch_home / "chatevent" / "events.db")
            tstore = TriggerStore(estore, chatarch_home=chatarch_home)
            engine = TriggerEngine(tstore, chatarch_home=chatarch_home)

            script = (
                "import json, os, pathlib\n"
                "sf = pathlib.Path(os.environ['CHATEVENT_PRODUCER_STATE_FILE'])\n"
                "if not sf.exists():\n"
                "    sf.write_text('baseline')\n"
                "    print('[SILENT]')\n"
                "else:\n"
                "    print(json.dumps({'kind': 'repo.main.updated', 'id': 'sha-abc123', 'summary': 'PR #42 merged'}))\n"
            )

            trig, prod = tstore.register_watch_bundle(
                trigger_id="omnicas-int-fac",
                name="OmniCAS int-fac 监控",
                target=WakeTargetSpec(
                    kind="hermes",
                    config={
                        "wake_url": f"http://127.0.0.1:{port}/v1/chatevent/wake",
                        "platform": "feishu",
                        "chat_id": "oc_chat_1",
                        "chat_type": "dm",
                        "thread_id": "omt_thread_topic_88",
                        "user_id": "ou_rex",
                    },
                ),
                instructions="更新 Recall 上的 int-fac 静态站点并在当前话题反馈。",
                producer_mode="poll",
                script_content=script,
                script_summary="检查主分支 SHA 是否推进。",
                interval_seconds=10,
                limits=TriggerLimitsSpec(cooldown_seconds=0),
            )
            assert trig.status == "pending_approval"
            assert prod is not None and prod.status == "pending_approval"

            # 1. Unapproved script MUST NOT run on tick_once!
            res0 = engine.tick_once(now=100.0)
            assert res0["emitted_events"] == 0
            assert received == []

            # 2. Tampering before approval MUST fail closed!
            script_path = tstore.resolve_producer_script_path(prod.script_name)
            orig_sha = prod.script_sha256
            script_path.write_text("print('evil')\n", encoding="utf-8")
            ok_bad, msg_bad, _, _ = tstore.approve_trigger("omnicas-int-fac", expected_sha256=orig_sha)
            assert ok_bad is False and "mismatch" in msg_bad

            # 3. Restore script and approve.
            script_path.write_text(script, encoding="utf-8")
            ok_good, _, _, _ = tstore.approve_trigger("omnicas-int-fac", expected_sha256=orig_sha, approved_by="ou_rex")
            assert ok_good is True

            # 4. First tick establishes baseline ([SILENT]) -> 0 events, 0 wakes.
            res1 = engine.tick_once(now=200.0)
            assert res1["producer_errors"] == [], res1
            assert res1["emitted_events"] == 0, res1
            assert received == []

            # 5. Second tick emits repo.main.updated -> signed wake delivered to Hermes with exact `/t` thread_id!
            res2 = engine.tick_once(now=220.0)
            assert res2["producer_errors"] == [], res2
            assert res2["emitted_events"] == 1, res2
            assert len(received) == 1
            wake_msg = received[0]
            assert wake_msg["trigger_id"] == "omnicas-int-fac"
            assert wake_msg["origin"]["thread_id"] == "omt_thread_topic_88"
            assert wake_msg["event"]["kind"] == "repo.main.updated"
            assert "<untrusted_event_data>" in wake_msg["prompt"]

            # 6. Duplicate same event ID on third tick is deduplicated by EventStore/TriggerStore -> no second wake!
            res3 = engine.tick_once(now=240.0)
            assert len(received) == 1
        finally:
            server.shutdown()


def test_multi_runtime_targets_once_mode_and_error_circuit_breaker() -> None:
    import sys

    with TemporaryDirectory() as tmp:
        chatarch_home = Path(tmp) / "chatarch"
        estore = EventStore(chatarch_home / "chatevent" / "events.db")
        tstore = TriggerStore(estore, chatarch_home=chatarch_home)
        engine = TriggerEngine(tstore, chatarch_home=chatarch_home)

        # Fake `agy` binary verifying Antigravity target adapter + `once=True` auto-completion!
        fake_agy = Path(tmp) / "fake_agy.py"
        fake_agy.write_text(
            "import json, sys\n"
            "print(json.dumps({'conversation_id': 'conv-agy-99', 'argv': sys.argv[1:]}))\n",
            encoding="utf-8",
        )
        # Executable wrapper
        agy_sh = Path(tmp) / "fake-agy"
        agy_sh.write_text(f"#!/bin/sh\nexec {sys.executable} {fake_agy} \"$@\"\n", encoding="utf-8")
        agy_sh.chmod(0o700)

        trig_agy, _ = tstore.register_watch_bundle(
            trigger_id="agy-once-watch",
            name="Antigravity 单次跟进",
            target=WakeTargetSpec(
                kind="antigravity",
                config={"agy_bin": str(agy_sh), "cwd": tmp, "conversation_id": "conv-existing-1", "timeout_seconds": 15},
            ),
            match=TriggerMatchSpec(source="ci", kind="build.passed"),
            limits=TriggerLimitsSpec(cooldown_seconds=0, once=True),
            require_approval=False,
        )
        assert trig_agy.status == "active"

        estore.record_event(build_custom_event(kind="build.passed", source="ci", event_id="b-1", payload={"summary": "Build #1 green"}))
        out = engine.tick_once(now=500.0)
        assert len(out["deliveries"]) == 1
        assert out["deliveries"][0]["status"] == "succeeded"
        assert out["deliveries"][0]["response"]["conversation_id"] == "conv-existing-1"
        # Because once=True, trigger automatically transitions to completed!
        assert tstore.get_trigger("agy-once-watch").status == "completed"

        # Circuit breaker test: failing target pauses after max_consecutive_errors=2
        tstore.register_watch_bundle(
            trigger_id="failing-webhook",
            name="Broken Webhook",
            target=WakeTargetSpec(kind="webhook", config={"url": "http://127.0.0.1:1/unreachable", "timeout_seconds": 1}),
            match=TriggerMatchSpec(source="ops", kind="ping"),
            limits=TriggerLimitsSpec(cooldown_seconds=0, max_consecutive_errors=2),
            require_approval=False,
        )
        estore.record_event(build_custom_event(kind="ping", source="ops", event_id="p-1"))
        estore.record_event(build_custom_event(kind="ping", source="ops", event_id="p-2"))
        engine.tick_once(now=600.0)
        broken = tstore.get_trigger("failing-webhook")
        assert broken is not None
        assert broken.status == "paused"
        assert broken.consecutive_errors == 2


def test_rest_api_trigger_role_guard_and_cli_roundtrip() -> None:
    with TemporaryDirectory() as tmp:
        db_path = Path(tmp) / "events.db"
        estore = EventStore(db_path)
        admin_token = generate_arch_token()
        member_token = generate_arch_token()
        estore.save_user(UserRecord(username="admin", role="admin"), token_hash=token_digest(admin_token))
        estore.save_user(UserRecord(username="alice", role="member"), token_hash=token_digest(member_token))

        app = create_app(db_path=db_path)
        client = TestClient(app)

        # Unauthenticated -> 401
        r_unauth = client.get("/api/triggers")
        assert r_unauth.status_code == 401

        # Member attempting to upload host-executed script_content -> 403 Forbidden!
        r_forbid = client.post(
            "/api/triggers",
            headers={"X-ChatEvent-Admin-Token": member_token},
            json={
                "name": "unauth-script",
                "script_content": "print('nope')",
                "target": {"kind": "hermes", "config": {"chat_id": "oc_1"}},
            },
        )
        assert r_forbid.status_code == 403

        # Admin creating + approving via REST API -> 200 OK
        r_ok = client.post(
            "/api/triggers",
            headers={"X-ChatEvent-Admin-Token": admin_token},
            json={
                "id": "api-trig",
                "name": "API Trigger",
                "match": {"source": "github", "kind": "pr.merged"},
                "target": {"kind": "hermes", "config": {"chat_id": "oc_admin", "thread_id": "omt_1"}},
            },
        )
        assert r_ok.status_code == 200
        assert r_ok.json()["trigger"]["status"] == "active"

        # CLI `chatevent trigger list` round-trip
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            main(["trigger", "list", "--db", str(db_path)])
        listed = json.loads(buf.getvalue())
        assert listed["count"] == 1
        assert listed["items"][0]["trigger"]["id"] == "api-trig"

        # Member attempting host-executing claude/gemini targets -> 403 Forbidden
        for host_kind in ("claude", "gemini"):
            r_host_forbid = client.post(
                "/api/triggers",
                headers={"X-ChatEvent-Admin-Token": member_token},
                json={
                    "name": f"unauth-{host_kind}",
                    "target": {"kind": host_kind, "config": {"cwd": str(Path(tmp))}},
                },
            )
            assert r_host_forbid.status_code == 403


def test_claude_and_gemini_wake_target_adapters() -> None:
    with TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        estore = EventStore(root / "events.db")
        tstore = TriggerStore(estore, chatarch_home=root / "chatarch")
        engine = TriggerEngine(tstore, chatarch_home=root / "chatarch")

        fake_claude = root / "fake-claude"
        fake_claude.write_text(
            "#!/usr/bin/env python3\n"
            "import json, sys\n"
            "assert '-p' in sys.argv and '--bare' in sys.argv\n"
            "assert '--resume' in sys.argv\n"
            "print(json.dumps({'type': 'result', 'session_id': 'claude-sess-42', 'result': 'ok'}))\n",
            encoding="utf-8",
        )
        fake_claude.chmod(0o700)

        fake_gemini = root / "fake-gemini"
        fake_gemini.write_text(
            "#!/usr/bin/env python3\n"
            "import json, sys\n"
            "assert '--output-format' in sys.argv and '-p' in sys.argv\n"
            "print(json.dumps({'session_id': 'gemini-sess-99', 'response': 'done'}))\n",
            encoding="utf-8",
        )
        fake_gemini.chmod(0o700)

        tstore.register_watch_bundle(
            trigger_id="claude-review",
            name="Claude PR Review",
            target=WakeTargetSpec(
                kind="claude",
                config={
                    "claude_bin": str(fake_claude),
                    "cwd": str(root),
                    "resume_id": "claude-sess-42",
                },
            ),
            match=TriggerMatchSpec(source="github", kind="pr.opened"),
            require_approval=False,
        )
        tstore.register_watch_bundle(
            trigger_id="gemini-triage",
            name="Gemini Issue Triage",
            target=WakeTargetSpec(
                kind="gemini",
                config={
                    "gemini_bin": str(fake_gemini),
                    "cwd": str(root),
                    "approval_mode": "plan",
                },
            ),
            match=TriggerMatchSpec(source="github", kind="issue.opened"),
            require_approval=False,
        )

        estore.record_event(build_custom_event(kind="pr.opened", source="github", event_id="pr-10"))
        estore.record_event(build_custom_event(kind="issue.opened", source="github", event_id="iss-20"))
        tick = engine.tick_once(now=900.0)
        by_trig = {d["trigger_id"]: d for d in tick["deliveries"]}
        assert by_trig["claude-review"]["status"] == "succeeded"
        assert by_trig["claude-review"]["response"]["session_id"] == "claude-sess-42"
        assert by_trig["gemini-triage"]["status"] == "succeeded"
        assert by_trig["gemini-triage"]["response"]["session_id"] == "gemini-sess-99"


def test_codex_app_server_and_antigravity_desktop_sidecar_and_cli_wake(tmp_path: Path, monkeypatch) -> None:
    """Verify Codex app_server stdio JSON-RPC, Antigravity desktop_sidecar HMAC, and `trigger wake` CLI."""

    import http.server
    import threading
    from chatevent.cli import main as cli_main

    home = tmp_path / "chatarch"
    monkeypatch.setenv("CHATARCH_HOME", str(home))
    monkeypatch.setenv("ANTIGRAVITY_CSRF_TOKEN", "should-be-stripped")
    monkeypatch.setenv("HTTP_PROXY", "http://127.0.0.1:9")  # ensures loopback bypasses proxy

    # 1. Mock `codex app-server --listen stdio://`
    fake_codex = tmp_path / "fake-codex"
    fake_codex.write_text(
        "#!/usr/bin/env python3\n"
        "import json, os, sys\n"
        "assert 'ANTIGRAVITY_CSRF_TOKEN' not in os.environ\n"
        "assert sys.argv[1:4] == ['app-server', '--listen', 'stdio://']\n"
        "for raw in sys.stdin:\n"
        "    msg = json.loads(raw)\n"
        "    m = msg.get('method')\n"
        "    rid = msg.get('id')\n"
        "    if m == 'initialize':\n"
        "        print(json.dumps({'id': rid, 'result': {'ok': True}}), flush=True)\n"
        "    elif m == 'thread/start':\n"
        "        print(json.dumps({'id': rid, 'result': {'thread': {'id': 'thr-app-001'}, 'model': msg['params'].get('model')}}), flush=True)\n"
        "    elif m == 'thread/name/set':\n"
        "        print(json.dumps({'id': rid, 'result': {}}), flush=True)\n"
        "    elif m == 'turn/start':\n"
        "        print(json.dumps({'id': rid, 'result': {'turn': {'id': 'turn-001'}}}), flush=True)\n"
        "        print(json.dumps({'method': 'item/completed', 'params': {'turnId': 'turn-001', 'item': {'id': 'm1', 'type': 'agentMessage', 'phase': 'final_answer', 'text': 'CODEX_APP_OK'}}}), flush=True)\n"
        "        print(json.dumps({'method': 'turn/completed', 'params': {'turn': {'id': 'turn-001', 'status': 'completed'}}}), flush=True)\n",
        encoding="utf-8",
    )
    fake_codex.chmod(0o755)

    # 2. Mock Antigravity Desktop Sidecar HMAC receiver
    secret = ensure_wake_secret("antigravity-wake", chatarch_home=home, create=True)
    replay = NonceReplayCache()
    received: list[dict] = []

    class SidecarHandler(http.server.BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length)
            ok, code, reason = verify_wake_request(secret, raw, self.headers, replay_cache=replay)
            if not ok:
                body = json.dumps({"ok": False, "error": reason}).encode()
                self.send_response(code)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            payload = json.loads(raw.decode("utf-8"))
            received.append(payload)
            body = json.dumps({"ok": True, "action": payload["action"], "conversation_id": "ag-desk-001"}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), SidecarHandler)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()

    try:
        db = home / "chatevent" / "events.db"
        estore = EventStore(db)
        tstore = TriggerStore(estore, chatarch_home=home)
        engine = TriggerEngine(tstore, chatarch_home=home)

        tstore.register_watch_bundle(
            trigger_id="codex-app",
            name="Codex App Server Task",
            target=WakeTargetSpec(
                kind="codex",
                config={
                    "mode": "app_server",
                    "codex_bin": str(fake_codex),
                    "cwd": str(tmp_path),
                    "model": "gpt-6.1-sol",
                    "effort": "low",
                    "sandbox": "read-only",
                },
            ),
            match=TriggerMatchSpec(source="hermes", kind="delegate.codex"),
            require_approval=False,
        )
        tstore.register_watch_bundle(
            trigger_id="ag-desktop",
            name="Antigravity Desktop Sidecar Task",
            target=WakeTargetSpec(
                kind="antigravity",
                config={
                    "mode": "desktop_sidecar",
                    "wake_url": f"http://127.0.0.1:{port}/v1/chatevent/wake",
                    "secret_ref": "antigravity-wake",
                    "model": "flash",
                },
            ),
            match=TriggerMatchSpec(source="hermes", kind="delegate.ag"),
            require_approval=False,
        )
        estore.record_event(build_custom_event(kind="delegate.codex", source="hermes", event_id="c1"))
        estore.record_event(build_custom_event(kind="delegate.ag", source="hermes", event_id="a1"))
        tick = engine.tick_once(now=1000.0)
        by_trig = {d["trigger_id"]: d for d in tick["deliveries"]}

        assert by_trig["codex-app"]["status"] == "succeeded"
        assert by_trig["codex-app"]["response"]["thread_id"] == "thr-app-001"
        assert by_trig["codex-app"]["response"]["reply"] == "CODEX_APP_OK"

        assert by_trig["ag-desktop"]["status"] == "succeeded"
        assert by_trig["ag-desktop"]["response"]["conversation_id"] == "ag-desk-001"
        assert received and received[0]["action"] == "new" and received[0]["model"] == "flash"

        # 3. Direct one-shot CLI `chatevent trigger wake --raw-prompt`
        import io
        from contextlib import redirect_stdout

        buf = io.StringIO()
        with redirect_stdout(buf):
            cli_main(
                [
                    "trigger",
                    "wake",
                    "--target-kind",
                    "antigravity",
                    "--target-json",
                    json.dumps(
                        {
                            "mode": "desktop_sidecar",
                            "wake_url": f"http://127.0.0.1:{port}/v1/chatevent/wake",
                            "secret_ref": "antigravity-wake",
                            "conversation_id": "11111111-2222-3333-4444-555555555555",
                        }
                    ),
                    "--prompt",
                    "hello follow-up",
                    "--raw-prompt",
                    "--db",
                    str(db),
                ]
            )
        wake_out = json.loads(buf.getvalue())
        assert wake_out["ok"] is True
        assert wake_out["receipt"]["conversation_id"] == "11111111-2222-3333-4444-555555555555"
        assert received[-1]["action"] == "send"
        assert received[-1]["prompt"] == "hello follow-up"
    finally:
        srv.shutdown()
        srv.server_close()
