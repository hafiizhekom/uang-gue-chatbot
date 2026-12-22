import json

from redis.asyncio import Redis

from app.schemas.transaction import PendingTransaction, UserContext


class StateService:
    def __init__(self, redis_client: Redis, ttl_seconds: int = 300) -> None:
        self.redis = redis_client
        self.ttl_seconds = ttl_seconds

    async def get_user_context(self, telegram_id: int) -> UserContext | None:
        raw = await self.redis.get(f"user_ctx:{telegram_id}")
        if raw is None:
            return None
        return UserContext.model_validate_json(raw)

    async def set_user_context(self, telegram_id: int, context: UserContext) -> None:
        await self.redis.set(
            f"user_ctx:{telegram_id}",
            context.model_dump_json(),
            ex=self.ttl_seconds,
        )

    async def save_pending_tx(self, pending: PendingTransaction) -> None:
        await self.redis.set(
            f"pending_tx:{pending.tx_id}",
            pending.model_dump_json(),
            ex=self.ttl_seconds,
        )

    async def get_pending_tx(self, tx_id: str) -> PendingTransaction | None:
        raw = await self.redis.get(f"pending_tx:{tx_id}")
        if raw is None:
            return None
        return PendingTransaction.model_validate_json(raw)

    async def delete_pending_tx(self, tx_id: str) -> None:
        await self.redis.delete(f"pending_tx:{tx_id}")

    async def get_chat_draft(self, chat_id: int) -> dict | None:
        raw = await self.redis.get(f"tg_draft:{chat_id}")
        if raw is None:
            return None
        return json.loads(raw)

    async def set_chat_draft(self, chat_id: int, draft: dict, ttl_seconds: int = 900) -> None:
        await self.redis.set(f"tg_draft:{chat_id}", json.dumps(draft), ex=ttl_seconds)

    async def delete_chat_draft(self, chat_id: int) -> None:
        await self.redis.delete(f"tg_draft:{chat_id}")
