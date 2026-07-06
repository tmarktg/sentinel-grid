import os

import redis

REDIS_URL = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
redis_client = redis.from_url(REDIS_URL, decode_responses=True)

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
    return f"fleet:sensor:{sensor_id}:latest"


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
