"""Small REST client for a running ChatEvent Event Hub."""

from __future__ import annotations

import http.client
import json
import os
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any


class ChatEventApiError(RuntimeError):
    """Raised when the ChatEvent REST API returns an HTTP or JSON error."""


@dataclass(frozen=True)
class ChatEventApiClient:
    """Thin client that maps Python calls to the public ChatEvent REST API."""

    base_url: str = "http://127.0.0.1:8765"
    timeout: float = 20.0
    admin_token: str | None = None
    username: str | None = None
    password: str | None = None

    def health(self) -> dict[str, Any]:
        return self._request("GET", "/api/health")

    def stats(self) -> dict[str, Any]:
        return self._request("GET", "/api/stats")

    def platforms(self) -> dict[str, Any]:
        return self._request("GET", "/api/platforms")

    def session(self) -> dict[str, Any]:
        return self._request("GET", "/api/session")

    def list_users(self) -> list[dict[str, Any]]:
        return self._request("GET", "/api/users")

    def create_user(
        self,
        *,
        username: str,
        display_name: str | None = None,
        role: str = "member",
        password: str | None = None,
    ) -> dict[str, Any]:
        return self._request(
            "POST",
            "/api/users",
            payload={
                "username": username,
                "password": password,
                "display_name": display_name,
                "role": role,
            },
        )

    def create_my_token(self) -> dict[str, Any]:
        return self._request("POST", "/api/me/token")

    def create_user_token(self, user_id: str) -> dict[str, Any]:
        return self._request(
            "POST",
            "/api/users/" + urllib.parse.quote(user_id, safe="") + "/token",
        )

    def delete_user(self, user_id: str) -> dict[str, Any]:
        return self._request(
            "DELETE",
            "/api/users/" + urllib.parse.quote(user_id, safe=""),
        )

    def schema(self, kind: str) -> dict[str, Any]:
        return self._request("GET", f"/api/schema/{kind}")

    def list_subscriptions(self, *, enabled: bool | None = None) -> list[dict[str, Any]]:
        return self._request("GET", "/api/subscriptions", query={"enabled": enabled})

    def get_subscription(self, subscription_id: str) -> dict[str, Any]:
        return self._request(
            "GET",
            "/api/subscriptions/" + urllib.parse.quote(subscription_id, safe=""),
        )

    def save_subscription(self, path: Path) -> dict[str, Any]:
        payload = json.loads(path.read_text(encoding="utf-8"))
        return self._request("POST", "/api/subscriptions", payload=payload)

    def delete_subscription(self, subscription_id: str) -> dict[str, Any]:
        return self._request(
            "DELETE",
            "/api/subscriptions/" + urllib.parse.quote(subscription_id, safe=""),
        )

    def list_events(
        self,
        *,
        source: str | None = None,
        kind: str | None = None,
        subscription_id: str | None = None,
        q: str | None = None,
        since: str | None = None,
        days: str | None = None,
        from_: str | None = None,
        to: str | None = None,
        limit: int | None = None,
    ) -> dict[str, Any]:
        return self._request(
            "GET",
            "/api/events",
            query={
                "source": source,
                "kind": kind,
                "subscription_id": subscription_id,
                "q": q,
                "since": since,
                "days": days,
                "from": from_,
                "to": to,
                "limit": limit,
            },
        )

    def get_event(self, dedupe_key: str) -> dict[str, Any]:
        return self._request(
            "GET",
            "/api/events/" + urllib.parse.quote(dedupe_key, safe=""),
        )

    def query_events(
        self, *, filter: dict[str, Any] | None = None, view_id: str | None = None,
        source: str | None = None, kind: str | None = None,
        subscription_id: str | None = None, sort: str | None = None,
        cursor: str | None = None, limit: int = 100,
    ) -> dict[str, Any]:
        return self._request("GET", "/api/query", query={
            "filter": json.dumps(filter, separators=(",", ":")) if filter is not None else None,
            "view_id": view_id, "source": source, "kind": kind,
            "subscription_id": subscription_id, "sort": sort,
            "cursor": cursor, "limit": limit,
        })

    def list_views(self) -> list[dict[str, Any]]:
        return self._request("GET", "/api/views")

    def get_view(self, view_id: str) -> dict[str, Any]:
        return self._request("GET", "/api/views/" + urllib.parse.quote(view_id, safe=""))

    def save_view(self, view: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", "/api/views", payload=view)

    def update_view(self, view_id: str, view: dict[str, Any]) -> dict[str, Any]:
        return self._request("PUT", "/api/views/" + urllib.parse.quote(view_id, safe=""), payload=view)

    def delete_view(self, view_id: str) -> dict[str, Any]:
        return self._request("DELETE", "/api/views/" + urllib.parse.quote(view_id, safe=""))

    def record_event(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", "/api/events", payload=payload)

    def record_json(self, path: Path) -> dict[str, Any]:
        payload = json.loads(path.read_text(encoding="utf-8"))
        return self.record_event(payload)

    def _request(
        self,
        method: str,
        path: str,
        *,
        query: dict[str, Any] | None = None,
        payload: Any | None = None,
    ) -> Any:
        url = _build_url(self.base_url, path, query=query)
        body = None
        headers = {"Accept": "application/json"}
        admin_token = self.admin_token or os.environ.get("CHATEVENT_ADMIN_TOKEN")
        password_session: tuple[str, str] | None = None
        if admin_token:
            headers["X-ChatEvent-Admin-Token"] = admin_token
        elif self.username and self.password:
            password_session = self._login_session()
            cookie, csrf = password_session
            headers["Cookie"] = cookie
            if method.upper() not in {"GET", "HEAD", "OPTIONS"}:
                headers["X-CSRF-Token"] = csrf
        if payload is not None:
            body = json.dumps(payload).encode("utf-8")
            headers["Content-Type"] = "application/json"
        request = urllib.request.Request(url, data=body, headers=headers, method=method)
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                raw = response.read().decode("utf-8")
        except urllib.error.HTTPError as error:
            detail = error.read().decode("utf-8", errors="replace")
            raise ChatEventApiError(f"{error.code} {error.reason}: {detail}") from error
        except urllib.error.URLError as error:
            raise ChatEventApiError(str(error.reason)) from error
        finally:
            if password_session is not None:
                self._logout_session(*password_session)
        if not raw:
            return None
        try:
            return json.loads(raw)
        except json.JSONDecodeError as error:
            raise ChatEventApiError(f"invalid JSON response from {url}: {error}") from error

    def _login_session(self) -> tuple[str, str]:
        url = _build_url(self.base_url, "/api/login")
        payload = json.dumps({"username": self.username, "password": self.password}).encode(
            "utf-8"
        )
        request = urllib.request.Request(
            url,
            data=payload,
            headers={"Accept": "application/json", "Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                cookie = response.headers.get("Set-Cookie", "")
                raw = response.read().decode("utf-8")
        except urllib.error.HTTPError as error:
            detail = error.read().decode("utf-8", errors="replace")
            raise ChatEventApiError(f"{error.code} {error.reason}: {detail}") from error
        if not cookie:
            raise ChatEventApiError("login succeeded but no session cookie was returned")
        try:
            login_payload = json.loads(raw)
        except json.JSONDecodeError as error:
            raise ChatEventApiError(f"invalid JSON response from {url}: {error}") from error
        csrf = login_payload.get("csrf_token")
        if not isinstance(csrf, str) or not csrf:
            raise ChatEventApiError("login succeeded but no CSRF token was returned")
        return cookie.split(";", 1)[0], csrf

    def _logout_session(self, cookie: str, csrf: str) -> None:
        request = urllib.request.Request(
            _build_url(self.base_url, "/api/logout"),
            headers={
                "Accept": "application/json",
                "Cookie": cookie,
                "X-CSRF-Token": csrf,
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                response.read()
        except (
            urllib.error.HTTPError,
            urllib.error.URLError,
            http.client.HTTPException,
            OSError,
        ):
            return

def _build_url(
    base_url: str,
    path: str,
    *,
    query: dict[str, Any] | None = None,
) -> str:
    url = urllib.parse.urljoin(base_url.rstrip("/") + "/", path.lstrip("/"))
    clean_query = {
        key: value
        for key, value in (query or {}).items()
        if value is not None and value != ""
    }
    if clean_query:
        url += "?" + urllib.parse.urlencode(clean_query)
    return url
