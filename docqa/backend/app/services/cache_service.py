"""
CacheService: wraps Redis for caching LLM responses and search results.

Why cache?
  - LLM API calls cost money and take time
  - Same question on the same document should return instantly on second ask
  - Rate limiting counters are stored here too
"""
import json
import hashlib
from typing import Optional, Any

import redis.asyncio as aioredis

from app.core.config import settings

_redis_client: Optional[aioredis.Redis] = None


async def get_redis() -> aioredis.Redis:
    global _redis_client
    if _redis_client is None:
        _redis_client = aioredis.from_url(
            settings.REDIS_URL,
            encoding="utf-8",
            decode_responses=True,
        )
    return _redis_client


async def close_redis():
    global _redis_client
    if _redis_client:
        await _redis_client.aclose()
        _redis_client = None


class CacheService:
    def __init__(self, redis_client: aioredis.Redis):
        self.redis = redis_client
        self.ttl = settings.CACHE_TTL

    @staticmethod
    def make_key(*parts: str) -> str:
        """Build a deterministic cache key and hash it to avoid length issues."""
        raw = ":".join(str(p) for p in parts)
        return "docqa:" + hashlib.md5(raw.encode()).hexdigest()

    async def get(self, key: str) -> Optional[Any]:
        val = await self.redis.get(key)
        if val is None:
            return None
        try:
            return json.loads(val)
        except json.JSONDecodeError:
            return val

    async def set(self, key: str, value: Any, ttl: int = None) -> bool:
        serialised = json.dumps(value) if not isinstance(value, str) else value
        return await self.redis.set(key, serialised, ex=ttl or self.ttl)

    async def delete(self, key: str) -> int:
        return await self.redis.delete(key)

    async def invalidate_document(self, doc_id: str):
        """Remove all cached entries for a specific document."""
        pattern = f"docqa:*{doc_id}*"
        keys = await self.redis.keys(pattern)
        if keys:
            await self.redis.delete(*keys)

    # ── Rate limiting ─────────────────────────────────────────────────────────

    async def check_rate_limit(self, identifier: str) -> tuple[bool, int]:
        """
        Sliding window rate limit.
        Returns (allowed: bool, remaining: int).
        """
        key = f"rate:{identifier}"
        pipe = self.redis.pipeline()
        pipe.incr(key)
        pipe.expire(key, settings.RATE_LIMIT_WINDOW)
        results = await pipe.execute()
        count = results[0]
        remaining = max(0, settings.RATE_LIMIT_REQUESTS - count)
        return count <= settings.RATE_LIMIT_REQUESTS, remaining
