"""Minimal Knack object-based REST API client (stdlib only)."""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Callable, Iterator

from .filters import Filter

BASE_URL = "https://api.knack.com/v1"

# transport(method, url, headers, body) -> (status, headers, body_bytes)
Transport = Callable[[str, str, dict, bytes | None], tuple[int, dict, bytes]]


class KnackError(Exception):
    def __init__(self, status: int, message: str, payload: Any = None):
        super().__init__(f"Knack API error {status}: {message}")
        self.status = status
        self.payload = payload


def urllib_transport(method: str, url: str, headers: dict, body: bytes | None) -> tuple[int, dict, bytes]:
    req = urllib.request.Request(url, data=body, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status, dict(resp.headers), resp.read()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers or {}), e.read()


class KnackClient:
    """Client for object-based requests (`/objects/object_X/records`).

    Uses the application id + REST API key, so keep it server-side only.
    """

    def __init__(self, app_id: str, api_key: str, *, base_url: str = BASE_URL,
                 transport: Transport | None = None, max_retries: int = 4,
                 sleep: Callable[[float], None] = time.sleep):
        self.app_id = app_id
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.transport = transport or urllib_transport
        self.max_retries = max_retries
        self.sleep = sleep

    # ------------------------------------------------------------ low level
    def request(self, method: str, path: str, *, params: dict | None = None, data: Any = None) -> Any:
        url = f"{self.base_url}{path}"
        if params:
            url += "?" + urllib.parse.urlencode({k: v for k, v in params.items() if v is not None})
        headers = {
            "X-Knack-Application-Id": self.app_id,
            "X-Knack-REST-API-Key": self.api_key,
            "Content-Type": "application/json",
        }
        body = json.dumps(data).encode() if data is not None else None
        for attempt in range(self.max_retries + 1):
            status, resp_headers, raw = self.transport(method, url, headers, body)
            if status == 429 and attempt < self.max_retries:
                retry_after = resp_headers.get("Retry-After") or resp_headers.get("retry-after")
                self.sleep(float(retry_after) if retry_after else 0.5 * 2 ** attempt)
                continue
            payload = json.loads(raw) if raw else None
            if status >= 400:
                message = (payload or {}).get("errors", raw.decode(errors="replace")) if isinstance(payload, dict) else raw.decode(errors="replace")
                raise KnackError(status, str(message), payload)
            return payload
        raise KnackError(429, "rate limited")

    # ------------------------------------------------------------ records
    def get_page(self, object_key: str, *, page: int = 1, rows_per_page: int = 1000,
                 filters: Filter | None = None, sort_field: str | None = None, sort_order: str = "asc") -> dict:
        params = {
            "page": page,
            "rows_per_page": rows_per_page,
            "filters": filters.to_param() if filters else None,
            "sort_field": sort_field,
            "sort_order": sort_order if sort_field else None,
        }
        return self.request("GET", f"/objects/{object_key}/records", params=params)

    def iter_records(self, object_key: str, **kwargs) -> Iterator[dict]:
        """Yield every record across all pages."""
        page = 1
        while True:
            data = self.get_page(object_key, page=page, **kwargs)
            yield from data.get("records", [])
            if page >= int(data.get("total_pages", 1) or 1):
                return
            page += 1

    def all_records(self, object_key: str, **kwargs) -> list[dict]:
        return list(self.iter_records(object_key, **kwargs))

    def get(self, object_key: str, record_id: str) -> dict:
        return self.request("GET", f"/objects/{object_key}/records/{record_id}")

    def create(self, object_key: str, fields: dict) -> dict:
        return self.request("POST", f"/objects/{object_key}/records", data=fields)

    def update(self, object_key: str, record_id: str, fields: dict) -> dict:
        return self.request("PUT", f"/objects/{object_key}/records/{record_id}", data=fields)

    def delete(self, object_key: str, record_id: str) -> dict:
        return self.request("DELETE", f"/objects/{object_key}/records/{record_id}")

    def upsert(self, object_key: str, match_field: str, value: Any, fields: dict) -> tuple[str, dict]:
        """Update the first record where `match_field is value`, else create one. Returns (action, record)."""
        found = self.get_page(object_key, rows_per_page=1, filters=Filter().where(match_field, "is", value))
        records = found.get("records", [])
        if records:
            return "updated", self.update(object_key, records[0]["id"], fields)
        return "created", self.create(object_key, {match_field: value, **fields})
