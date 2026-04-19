"""
Redis client + Redlock implementation.

Redlock algorithm (simplified single-node for dev; production requires N>=3 nodes):
  1. Generate a unique token per lock acquisition attempt
  2. SET lock:{resource} {token} NX PX {ttl_ms} — atomic: only succeeds if key absent
  3. Lock is acquired only if SET returned OK
  4. On release: Lua script validates token ownership before DEL (prevents stale release)

Why token validation on release?
  If a process holds lock, its TTL expires (slow operation), another process acquires the
  same lock. The first process must NOT release the second process's lock. The Lua script
  makes GET+DEL atomic — no race between checking and deleting.
"""
import uuid
import redis.asyncio as aioredis
from app.config import settings

_redis: aioredis.Redis | None = None

RELEASE_SCRIPT = """
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
else
    return 0
end
"""


async def get_redis() -> aioredis.Redis:
    global _redis
    if _redis is None:
        _redis = aioredis.from_url(settings.redis_url, decode_responses=True)
    return _redis


async def close_redis():
    global _redis
    if _redis:
        await _redis.aclose()
        _redis = None


async def acquire_lock(resource: str, ttl_ms: int = 5000) -> str | None:
    """
    Try to acquire distributed lock. Returns lock token if acquired, None if not.
    ttl_ms: lock auto-expires after this many milliseconds (safety net for crashed holders).
    """
    redis = await get_redis()
    token = str(uuid.uuid4())
    key = f"lock:{resource}"
    acquired = await redis.set(key, token, nx=True, px=ttl_ms)
    return token if acquired else None


async def release_lock(resource: str, token: str) -> bool:
    """Release lock only if we still own it (token matches)."""
    redis = await get_redis()
    key = f"lock:{resource}"
    result = await redis.eval(RELEASE_SCRIPT, 1, key, token)
    return bool(result)


async def set_hold(seat_id: str, user_id: str, ttl_seconds: int):
    redis = await get_redis()
    await redis.setex(f"hold:{seat_id}", ttl_seconds, user_id)


async def delete_hold(seat_id: str):
    redis = await get_redis()
    await redis.delete(f"hold:{seat_id}")


async def get_seat_availability(event_id: str) -> int | None:
    redis = await get_redis()
    val = await redis.get(f"avail:{event_id}")
    return int(val) if val is not None else None


async def set_seat_availability(event_id: str, count: int, ttl: int = 5):
    redis = await get_redis()
    await redis.setex(f"avail:{event_id}", ttl, count)


async def decrement_availability(event_id: str, seats: int) -> int:
    """Atomically decrement. Returns new count. If key missing, returns -1 (cache miss — proceed to DB)."""
    redis = await get_redis()
    lua = """
    local count = redis.call('GET', KEYS[1])
    if count == false then
        return -1
    end
    local n = tonumber(count)
    if n < tonumber(ARGV[1]) then
        return -2
    end
    return redis.call('DECRBY', KEYS[1], tonumber(ARGV[1]))
    """
    return int(await redis.eval(lua, 1, f"avail:{event_id}", seats))


async def increment_availability(event_id: str, seats: int):
    redis = await get_redis()
    await redis.incrby(f"avail:{event_id}", seats)
