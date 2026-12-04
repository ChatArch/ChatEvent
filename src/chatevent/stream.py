"""Generic event emission and cursor-backed incremental watch streams."""

from __future__ import annotations

import json
import os
import time
import uuid
from collections.abc import Callable, Iterable, Iterator
from datetime import datetime
from hashlib import sha256
from pathlib import Path
from typing import Any

from .client import ChatEventApiClient
from .model import (
    ActorDescriptor,
    CaptureMode,
    ChatEvent,
    target_from_string,
    utc_now,
)
from .query import encode_cursor, query_fingerprint, validate_filter
from .state import set_private_file_mode
from .store import EventStore, StoredEvent

SILENT_SENTINEL = "[SILENT]"


def combine_filter_shortcuts(
    filter_expr: dict[str, Any] | None,
    *,
    source: str | None = None,
    kind: str | None = None,
    subscription_id: str | None = None,
) -> dict[str, Any] | None:
    """Validate *filter_expr* and combine it with optional equality shortcuts."""

    normalized = validate_filter(filter_expr)
    shortcuts: list[dict[str, Any]] = [
        {"field": field, "op": "eq", "value": value}
        for field, value in (
            ("source", source),
            ("kind", kind),
            ("subscription_id", subscription_id),
        )
        if value is not None and str(value).strip()
    ]
    if not shortcuts:
        return normalized
    if normalized is None:
        return shortcuts[0] if len(shortcuts) == 1 else {"all": shortcuts}
    return {"all": [normalized, *shortcuts]}


def build_custom_event(
    *,
    kind: str,
    source: str = "custom",
    event_id: str | None = None,
    dedupe_seed: str | None = None,
    occurred_at: datetime | str | None = None,
    capture_mode: CaptureMode | str = CaptureMode.SCRIPT,
    instance: str | None = None,
    subscription_id: str | None = None,
    target: str | None = None,
    conversation_id: str | None = None,
    subject_id: str | None = None,
    subject_type: str | None = None,
    actor_id: str | None = None,
    actor_display: str | None = None,
    actor_role: str | None = None,
    url: str | None = None,
    payload: dict[str, Any] | None = None,
    raw_payload: Any = None,
    metadata: dict[str, Any] | None = None,
    tags: list[str] | None = None,
) -> ChatEvent:
    """Build a validated ChatEvent from ergonomic generic fields."""

    clean_source = source.strip() or "custom"
    clean_kind = kind.strip()
    if not clean_kind:
        raise ValueError("kind must not be empty")

    if event_id is not None and event_id.strip():
        resolved_id = event_id.strip()
    elif dedupe_seed is not None and dedupe_seed.strip():
        digest = sha256(f"{clean_source}:{clean_kind}:{dedupe_seed.strip()}".encode("utf-8")).hexdigest()[:24]
        resolved_id = f"seed-{digest}"
    else:
        resolved_id = f"evt-{uuid.uuid4().hex}"

    if occurred_at is None:
        resolved_occurred = utc_now()
    elif isinstance(occurred_at, str):
        resolved_occurred = datetime.fromisoformat(occurred_at.replace("Z", "+00:00"))
    else:
        resolved_occurred = occurred_at

    mode = capture_mode if isinstance(capture_mode, CaptureMode) else CaptureMode(str(capture_mode).strip())
    carrier = target_from_string(clean_source, target) if target else None
    actor = (
        ActorDescriptor(id=actor_id, display=actor_display, role=actor_role)
        if any((actor_id, actor_display, actor_role))
        else None
    )

    return ChatEvent(
        id=resolved_id,
        source=clean_source,
        instance=instance,
        kind=clean_kind,
        occurred_at=resolved_occurred,
        capture_mode=mode,
        subscription_id=subscription_id,
        target=carrier,
        actor=actor,
        conversation_id=conversation_id,
        subject_id=subject_id,
        subject_type=subject_type,
        url=url,
        payload=dict(payload or {}),
        raw_payload=raw_payload,
        metadata=dict(metadata or {}),
        tags=list(tags or []),
    )


def parse_ndjson_event_line(
    line: str,
    *,
    default_source: str = "custom",
    default_capture_mode: CaptureMode | str = CaptureMode.STREAM,
    default_subscription_id: str | None = None,
    default_instance: str | None = None,
    default_tags: list[str] | None = None,
) -> ChatEvent | None:
    """Parse one NDJSON line into a ChatEvent, ignoring blanks and ``[SILENT]``.

    Accepts either a full ``ChatEvent`` JSON object or a lightweight shorthand
    object containing at least ``kind`` (plus optional ``id``, ``dedupe_seed``,
    ``source``, ``summary``, ``payload``, ``target``, ``url``, ``tags``,
    ``metadata``, ``occurred_at``, ``actor_id``, ``actor_display``, ``actor_role``).
    """

    stripped = line.strip()
    if not stripped or stripped == SILENT_SENTINEL:
        return None
    data = json.loads(stripped)
    if not isinstance(data, dict):
        raise ValueError("NDJSON event line must decode to a JSON object")

    if "schema_version" in data and "occurred_at" in data and "capture_mode" in data and "id" in data:
        return ChatEvent.model_validate(data)

    kind = data.get("kind")
    if not isinstance(kind, str) or not kind.strip():
        raise ValueError("event object must include a non-empty 'kind' string")

    payload = data.get("payload")
    if payload is None:
        payload_dict: dict[str, Any] = {}
    elif isinstance(payload, dict):
        payload_dict = dict(payload)
    else:
        raise ValueError("'payload' must be a JSON object when provided")

    if "summary" in data and "summary" not in payload_dict and data["summary"] is not None:
        payload_dict["summary"] = data["summary"]

    merged_tags = list(default_tags or [])
    raw_tags = data.get("tags")
    if isinstance(raw_tags, list):
        merged_tags.extend(str(tag) for tag in raw_tags)

    return build_custom_event(
        kind=kind,
        source=str(data.get("source") or default_source),
        event_id=str(data["id"]) if data.get("id") is not None else None,
        dedupe_seed=str(data["dedupe_seed"]) if data.get("dedupe_seed") is not None else None,
        occurred_at=data.get("occurred_at"),
        capture_mode=data.get("capture_mode") or default_capture_mode,
        instance=data.get("instance") if data.get("instance") is not None else default_instance,
        subscription_id=(
            str(data["subscription_id"])
            if data.get("subscription_id") is not None
            else default_subscription_id
        ),
        target=str(data["target"]) if data.get("target") is not None else None,
        conversation_id=str(data["conversation_id"]) if data.get("conversation_id") is not None else None,
        subject_id=str(data["subject_id"]) if data.get("subject_id") is not None else None,
        subject_type=str(data["subject_type"]) if data.get("subject_type") is not None else None,
        actor_id=str(data["actor_id"]) if data.get("actor_id") is not None else None,
        actor_display=str(data["actor_display"]) if data.get("actor_display") is not None else None,
        actor_role=str(data["actor_role"]) if data.get("actor_role") is not None else None,
        url=str(data["url"]) if data.get("url") is not None else None,
        payload=payload_dict,
        raw_payload=data.get("raw_payload"),
        metadata=data.get("metadata") if isinstance(data.get("metadata"), dict) else None,
        tags=merged_tags,
    )


def emit_event_lines(
    lines: Iterable[str],
    *,
    sink: Callable[[ChatEvent], dict[str, Any]],
    default_source: str = "custom",
    default_capture_mode: CaptureMode | str = CaptureMode.STREAM,
    default_subscription_id: str | None = None,
    default_instance: str | None = None,
    default_tags: list[str] | None = None,
) -> list[dict[str, Any]]:
    """Parse and emit a stream of NDJSON event lines into *sink*."""

    results: list[dict[str, Any]] = []
    for line in lines:
        event = parse_ndjson_event_line(
            line,
            default_source=default_source,
            default_capture_mode=default_capture_mode,
            default_subscription_id=default_subscription_id,
            default_instance=default_instance,
            default_tags=default_tags,
        )
        if event is None:
            continue
        results.append(sink(event))
    return results


def load_cursor_file(path: Path) -> str | None:
    """Read a persisted cursor token from *path*, returning None if missing."""

    if not path.exists():
        return None
    raw = path.read_text(encoding="utf-8").strip()
    if not raw:
        return None
    try:
        data = json.loads(raw)
        if isinstance(data, dict):
            cursor = data.get("cursor")
            return str(cursor) if isinstance(cursor, str) and cursor.strip() else None
    except json.JSONDecodeError:
        return raw
    return None


def save_cursor_file(path: Path, cursor: str) -> None:
    """Atomically persist *cursor* to *path* with private 0600 permissions."""

    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    payload = json.dumps({"cursor": cursor, "updated_at": utc_now().isoformat()}, ensure_ascii=False)
    tmp.write_text(payload + "\n", encoding="utf-8")
    set_private_file_mode(tmp)
    os.replace(tmp, path)
    set_private_file_mode(path)


def format_watch_record(stored: StoredEvent, *, cursor: str | None) -> dict[str, Any]:
    """Serialize one stored event for NDJSON / SSE incremental watch streams."""

    return {
        "sequence": stored.sequence,
        "cursor": cursor,
        "dedupe_key": stored.dedupe_key,
        "seen_count": stored.seen_count,
        "first_captured_at": stored.first_captured_at,
        "last_captured_at": stored.last_captured_at,
        "event": stored.event.to_dict(),
    }


def resolve_local_head_cursor(
    store: EventStore,
    *,
    filter_expr: dict[str, Any] | None,
    owner_user_id: str | None = None,
) -> str | None:
    """Return an ascending cursor positioned at the current latest event offset."""

    asc_fingerprint = query_fingerprint(filter_expr, "asc", owner_user_id)
    page = store.query_events(
        filter_expr=None,
        sort="desc",
        limit=1,
        owner_user_id=owner_user_id,
    )
    if not page.items or page.items[0].sequence is None:
        return None
    return encode_cursor(page.items[0].sequence, asc_fingerprint)


def iter_local_watch_events(
    store: EventStore,
    *,
    filter_expr: dict[str, Any] | None = None,
    view_id: str | None = None,
    source: str | None = None,
    kind: str | None = None,
    subscription_id: str | None = None,
    cursor: str | None = None,
    cursor_file: Path | None = None,
    from_now: bool = True,
    poll_interval: float = 1.0,
    limit: int = 50,
    max_events: int | None = None,
    timeout: float | None = None,
    owner_user_id: str | None = None,
    on_ready: Callable[[str | None], None] | None = None,
) -> Iterator[dict[str, Any]]:
    """Yield matching events incrementally from a local EventStore in ascending seq order."""

    if view_id and filter_expr is not None:
        raise ValueError("use filter_expr or view_id, not both")
    base_filter = filter_expr
    if view_id:
        view = store.get_view(view_id)
        if view is None:
            raise ValueError(f"view not found: {view_id}")
        base_filter = view.filter
    effective_filter = combine_filter_shortcuts(
        base_filter,
        source=source,
        kind=kind,
        subscription_id=subscription_id,
    )
    asc_fingerprint = query_fingerprint(effective_filter, "asc", owner_user_id)

    current_cursor = cursor
    if current_cursor is None and cursor_file is not None:
        current_cursor = load_cursor_file(cursor_file)
    if current_cursor is None and from_now:
        current_cursor = resolve_local_head_cursor(
            store,
            filter_expr=effective_filter,
            owner_user_id=owner_user_id,
        )
        if current_cursor is not None and cursor_file is not None:
            save_cursor_file(cursor_file, current_cursor)

    if on_ready is not None:
        on_ready(current_cursor)

    deadline = time.monotonic() + timeout if timeout is not None else None
    emitted = 0
    interval = max(0.05, float(poll_interval))

    while True:
        page = store.query_events(
            filter_expr=effective_filter,
            sort="asc",
            limit=limit,
            cursor=current_cursor,
            owner_user_id=owner_user_id,
        )
        for item in page.items:
            item_cursor = (
                encode_cursor(item.sequence, asc_fingerprint)
                if item.sequence is not None
                else page.next_cursor
            )
            if item_cursor is not None:
                current_cursor = item_cursor
                if cursor_file is not None:
                    save_cursor_file(cursor_file, current_cursor)
            yield format_watch_record(item, cursor=item_cursor)
            emitted += 1
            if max_events is not None and emitted >= max_events:
                return

        if deadline is not None and time.monotonic() >= deadline:
            return
        if not page.has_more:
            sleep_for = interval
            if deadline is not None:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    return
                sleep_for = min(sleep_for, remaining)
            time.sleep(sleep_for)


def iter_api_watch_events(
    client: ChatEventApiClient,
    *,
    filter_expr: dict[str, Any] | None = None,
    view_id: str | None = None,
    source: str | None = None,
    kind: str | None = None,
    subscription_id: str | None = None,
    cursor: str | None = None,
    cursor_file: Path | None = None,
    from_now: bool = True,
    poll_interval: float = 1.0,
    limit: int = 50,
    max_events: int | None = None,
    timeout: float | None = None,
    on_ready: Callable[[str | None], None] | None = None,
) -> Iterator[dict[str, Any]]:
    """Yield matching events incrementally from a remote ChatEvent API in ascending seq order."""

    if view_id and filter_expr is not None:
        raise ValueError("use filter_expr or view_id, not both")

    current_cursor = cursor
    if current_cursor is None and cursor_file is not None:
        current_cursor = load_cursor_file(cursor_file)
    if current_cursor is None and from_now:
        # Advance through existing matching pages once to obtain a valid ascending cursor at head.
        probe_cursor: str | None = None
        while True:
            probe = client.query_events(
                filter=filter_expr,
                view_id=view_id,
                source=source,
                kind=kind,
                subscription_id=subscription_id,
                sort="asc",
                cursor=probe_cursor,
                limit=500,
            )
            if probe.get("next_cursor"):
                probe_cursor = str(probe["next_cursor"])
            if not probe.get("has_more"):
                break
        current_cursor = probe_cursor
        if current_cursor is not None and cursor_file is not None:
            save_cursor_file(cursor_file, current_cursor)

    if on_ready is not None:
        on_ready(current_cursor)

    deadline = time.monotonic() + timeout if timeout is not None else None
    emitted = 0
    interval = max(0.05, float(poll_interval))

    while True:
        page = client.query_events(
            filter=filter_expr,
            view_id=view_id,
            source=source,
            kind=kind,
            subscription_id=subscription_id,
            sort="asc",
            cursor=current_cursor,
            limit=limit,
        )
        items = page.get("items") or []
        next_cursor = page.get("next_cursor")
        for idx, item in enumerate(items):
            record_cursor = next_cursor if idx == len(items) - 1 else None
            yield {
                "sequence": item.get("sequence"),
                "cursor": record_cursor,
                "dedupe_key": item.get("dedupe_key"),
                "seen_count": item.get("seen_count"),
                "first_captured_at": item.get("first_captured_at"),
                "last_captured_at": item.get("last_captured_at"),
                "event": item.get("event"),
            }
            emitted += 1
            if max_events is not None and emitted >= max_events:
                if next_cursor and idx == len(items) - 1:
                    current_cursor = str(next_cursor)
                    if cursor_file is not None:
                        save_cursor_file(cursor_file, current_cursor)
                return

        if next_cursor:
            current_cursor = str(next_cursor)
            if cursor_file is not None:
                save_cursor_file(cursor_file, current_cursor)

        if deadline is not None and time.monotonic() >= deadline:
            return
        if not page.get("has_more"):
            sleep_for = interval
            if deadline is not None:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    return
                sleep_for = min(sleep_for, remaining)
            time.sleep(sleep_for)
