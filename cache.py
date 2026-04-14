"""Caching layer — Redis when available, in-memory fallback for local dev.

Caches API responses to reduce external calls and costs.
Default TTLs:
  - Salesforce account/contact data: 1 hour (territory doesn't change often)
  - Glean internal intel: 4 hours (docs don't change fast)
  - Outreach sequence state: 15 minutes (more dynamic)
  - Claude-generated angles: 1 hour
  - User mapping (Slack → SF): 24 hours
"""
import json
import time
import logging
from typing import Optional
import config

_redis_client = None
_memory_cache: dict[str, tuple[float, str]] = {}  # key → (expires_at, json_value)

# TTLs in seconds
TTL_SALESFORCE = 3600      # 1 hour
TTL_GLEAN = 14400          # 4 hours
TTL_OUTREACH = 900         # 15 minutes
TTL_CLAUDE_ANGLE = 3600    # 1 hour
TTL_USER_MAPPING = 86400   # 24 hours


def _get_redis():
    """Lazily connect to Redis. Returns None if unavailable."""
    global _redis_client
    if _redis_client is not None:
        return _redis_client

    redis_url = getattr(config, "REDIS_URL", "")
    if not redis_url:
        return None

    try:
        import redis
        _redis_client = redis.from_url(redis_url, decode_responses=True)
        _redis_client.ping()
        logging.info("[cache] Connected to Redis")
        return _redis_client
    except Exception as exc:
        logging.info(f"[cache] Redis unavailable ({exc}), using in-memory cache")
        _redis_client = False  # Don't retry
        return None


def get(key: str) -> Optional[dict | list | str]:
    """Get a cached value. Returns None on miss."""
    r = _get_redis()

    if r:
        val = r.get(key)
        if val:
            return json.loads(val)
        return None

    # In-memory fallback
    if key in _memory_cache:
        expires_at, val = _memory_cache[key]
        if time.time() < expires_at:
            return json.loads(val)
        del _memory_cache[key]
    return None


def set(key: str, value, ttl: int = 3600) -> None:
    """Cache a value with a TTL (in seconds)."""
    serialized = json.dumps(value, default=str)
    r = _get_redis()

    if r:
        r.setex(key, ttl, serialized)
        return

    # In-memory fallback
    _memory_cache[key] = (time.time() + ttl, serialized)


def invalidate(pattern: str) -> None:
    """Remove cached keys matching a pattern."""
    r = _get_redis()

    if r:
        for key in r.scan_iter(match=pattern):
            r.delete(key)
        return

    # In-memory fallback
    to_delete = [k for k in _memory_cache if pattern.replace("*", "") in k]
    for k in to_delete:
        del _memory_cache[k]


# ── Convenience key builders ────────────────────────────────────────────────

def sf_accounts_key(sdr_user_id: str) -> str:
    return f"sf:accounts:{sdr_user_id}"

def sf_contacts_key(account_id: str) -> str:
    return f"sf:contacts:{account_id}"

def glean_key(company: str) -> str:
    return f"glean:{company}"

def outreach_key(contact_email: str) -> str:
    return f"outreach:{contact_email}"

def angle_key(contact_name: str, company: str) -> str:
    return f"angle:{contact_name}:{company}"

def user_map_key(slack_user_id: str) -> str:
    return f"usermap:{slack_user_id}"
