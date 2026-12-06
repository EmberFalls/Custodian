"""Redis cache behavior without requiring a local Redis service."""

import json

from custodian.storage.redis import RedisLiveState


class FakePipeline:
    def __init__(self, client):
        self.client = client

    def set(self, key, value, ex):
        self.client.set(key, value, ex)
        return self

    def lpush(self, key, value):
        self.client.lpush(key, value)
        return self

    def ltrim(self, key, start, end):
        self.client.ltrim(key, start, end)
        return self

    def expire(self, key, seconds):
        self.client.expire(key, seconds)
        return self

    def execute(self):
        return []


class FakeRedis:
    def __init__(self):
        self.values = {}
        self.lists = {}
        self.expirations = {}

    def ping(self):
        return True

    def set(self, key, value, ex):
        self.values[key] = value
        self.expirations[key] = ex

    def lpush(self, key, value):
        self.lists.setdefault(key, []).insert(0, value)

    def ltrim(self, key, start, end):
        self.lists[key] = self.lists[key][start : end + 1]

    def expire(self, key, seconds):
        self.expirations[key] = seconds

    def pipeline(self, transaction):
        assert transaction is True
        return FakePipeline(self)


def test_redis_live_state_only_caches_bounded_json_metadata():
    client = FakeRedis()
    state = RedisLiveState(
        "redis://127.0.0.1:6379/0", namespace="custodian:test", ttl_seconds=60, client=client
    )
    state.initialize()
    state.set_snapshot("replay_status", {"state": "IDLE", "packets": 0})
    state.publish_event({"event_type": "capture.ready", "payload": {"capture_id": "capture-1"}})

    assert json.loads(client.values["custodian:test:replay_status"])["state"] == "IDLE"
    assert json.loads(client.values["custodian:test:latest_event"])["event_type"] == "capture.ready"
    assert len(client.lists["custodian:test:recent_events"]) == 1
    assert client.expirations["custodian:test:recent_events"] == 60
