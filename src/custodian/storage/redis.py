"""Optional Redis cache for bounded, non-durable live telemetry."""

from __future__ import annotations

import json
from typing import Any


class RedisLiveState:
    """Cache only API telemetry and event metadata; never raw packet content."""

    def __init__(self, url: str, *, namespace: str, ttl_seconds: int, client: Any | None = None) -> None:
        if ttl_seconds <= 0:
            raise ValueError("Redis TTL must be positive")
        if client is None:
            try:
                from redis import Redis
            except ImportError as exc:  # pragma: no cover - depends on optional extra
                raise RuntimeError(
                    "Redis live state requires the 'pilot' dependency extra: pip install '.[pilot]'"
                ) from exc
            client = Redis.from_url(url, decode_responses=True, socket_connect_timeout=1, socket_timeout=1)
        self.client = client
        self.namespace = namespace.rstrip(":")
        self.ttl_seconds = ttl_seconds

    def initialize(self) -> None:
        if not self.client.ping():
            raise RuntimeError("Redis ping did not return success")

    def _key(self, name: str) -> str:
        return f"{self.namespace}:{name}"

    def set_snapshot(self, name: str, payload: dict) -> None:
        self.client.set(self._key(name), json.dumps(payload, sort_keys=True, default=str), ex=self.ttl_seconds)

    def publish_event(self, payload: dict) -> None:
        encoded = json.dumps(payload, sort_keys=True, default=str)
        events_key = self._key("recent_events")
        pipe = self.client.pipeline(transaction=True)
        pipe.set(self._key("latest_event"), encoded, ex=self.ttl_seconds)
        pipe.lpush(events_key, encoded)
        pipe.ltrim(events_key, 0, 499)
        pipe.expire(events_key, self.ttl_seconds)
        pipe.execute()
