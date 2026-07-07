import os

import redis

REDIS_URL = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
redis_client = redis.from_url(REDIS_URL, decode_responses=True)

_KEY_PREFIX = "fleet:sensor:"
_KEY_SUFFIX = ":latest"

# Only overwrite the cached "latest reading" for a sensor if the incoming
# reading is at least as new as what's cached (>=, not >, so an idempotent
# retry that corrects the value for the same reading_time still refreshes
# the cache). Without this check, an out-of-order/delayed delivery would
# make the fleet-state cache regress to a stale value even though the
# correct latest reading is still in TimescaleDB. Comparison + write happen
# atomically in Lua so concurrent ingests for the same sensor can't race
# each other.
_SET_IF_NEWER = redis_client.register_script(
    """
    local current = redis.call('HGET', KEYS[1], 'reading_time')
    if (not current) or (tonumber(ARGV[1]) >= tonumber(current)) then
        redis.call('HSET', KEYS[1],
            'reading_time', ARGV[1],
            'sensor_type', ARGV[2],
            'value', ARGV[3],
            'unit', ARGV[4]
        )
        return 1
    end
    return 0
    """
)


def _key(sensor_id: str) -> str:
    return f"{_KEY_PREFIX}{sensor_id}{_KEY_SUFFIX}"


def update_latest(
    sensor_id: str,
    sensor_type: str,
    reading_time_epoch: float,
    value: float,
    unit: str | None,
) -> bool:
    result = _SET_IF_NEWER(
        keys=[_key(sensor_id)],
        args=[reading_time_epoch, sensor_type, value, unit or ""],
    )
    return bool(result)


def get_latest(sensor_id: str) -> dict[str, str] | None:
    data = redis_client.hgetall(_key(sensor_id))
    return data or None


def list_latest() -> dict[str, dict[str, str]]:
    """Latest cached reading for every sensor that has ever reported."""
    result: dict[str, dict[str, str]] = {}
    for key in redis_client.scan_iter(match=f"{_KEY_PREFIX}*{_KEY_SUFFIX}"):
        sensor_id = key[len(_KEY_PREFIX) : -len(_KEY_SUFFIX)]
        data = redis_client.hgetall(key)
        if data:
            result[sensor_id] = data
    return result


def get_fleet_health() -> float | None:
    """Fleet-health score published by the analytics engine, if it's run yet."""
    value = redis_client.get("fleet:health")
    return float(value) if value is not None else None
