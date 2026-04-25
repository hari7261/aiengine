import json
import uuid
from dataclasses import asdict, dataclass
from time import time

from redis.asyncio import Redis

from app.core.config import get_settings


@dataclass
class MessageJob:
    phone_number: str
    business_name: str
    text: str | None = None
    image_url: str | None = None
    telegram_chat_id: str | None = None
    timestamp: int | None = None
    attempts: int = 0
    job_id: str = ""

    def __post_init__(self) -> None:
        if not self.job_id:
            self.job_id = str(uuid.uuid4())


class RedisQueue:
    def __init__(self) -> None:
        self.settings = get_settings()
        self._memory_jobs: list[str] = []
        self._memory_keys: dict[str, float] = {}
        if self.settings.redis_url.startswith("memory://"):
            self.redis = None
            return
        self.redis = Redis.from_url(self.settings.redis_url, decode_responses=True)

    async def enqueue(self, job: MessageJob) -> str:
        if self.redis is None:
            self._memory_jobs.append(json.dumps(asdict(job)))
            return job.job_id
        await self.redis.rpush(self.settings.queue_name, json.dumps(asdict(job)))
        return job.job_id

    async def pop(self, timeout: int = 5) -> MessageJob | None:
        if self.redis is None:
            if not self._memory_jobs:
                return None
            return MessageJob(**json.loads(self._memory_jobs.pop(0)))
        item = await self.redis.blpop(self.settings.queue_name, timeout=timeout)
        if not item:
            return None
        _, payload = item
        return MessageJob(**json.loads(payload))

    async def mark_duplicate_if_exists(self, key: str, ttl_seconds: int) -> bool:
        if self.redis is None:
            now = time()
            self._memory_keys = {k: expiry for k, expiry in self._memory_keys.items() if expiry > now}
            if key in self._memory_keys:
                return True
            self._memory_keys[key] = now + ttl_seconds
            return False
        created = await self.redis.set(key, "1", ex=ttl_seconds, nx=True)
        return not bool(created)

    async def close(self) -> None:
        if self.redis is None:
            return
        await self.redis.aclose()
