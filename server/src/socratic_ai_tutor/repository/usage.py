from decimal import Decimal

from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from socratic_ai_tutor.models import Usage
from socratic_ai_tutor.utils.usage import calculate_llm_cost, calculate_tts_cost


class UsageRepository:
    @staticmethod
    async def create_usage(
        db: AsyncSession,
        user_id: int,
        conversation_id: int,
        message_id: int,
        type: str,
        model: str,
        prompt_tokens: int | None = None,
        prompt_cache_hit_tokens: int | None = None,
        prompt_cache_miss_tokens: int | None = None,
        completion_tokens: int | None = None,
        reasoning_tokens: int | None = None,
        total_tokens: int | None = None,
        characters: int | None = None,
    ):
        usage = Usage(
            user_id=user_id,
            conversation_id=conversation_id,
            message_id=message_id,
            type=type,
            model=model,
            prompt_tokens=prompt_tokens,
            prompt_cache_hit_tokens=prompt_cache_hit_tokens,
            prompt_cache_miss_tokens=prompt_cache_miss_tokens,
            completion_tokens=completion_tokens,
            reasoning_tokens=reasoning_tokens,
            total_tokens=total_tokens,
            characters=characters,
            cost=calculate_llm_cost(model, prompt_cache_hit_tokens or 0, prompt_cache_miss_tokens or 0,
                                    completion_tokens or 0) if type == 'llm' else calculate_tts_cost(model, characters or 0)
        )
        db.add(usage)
        await db.commit()
        await db.refresh(usage)
        return usage.id

    @staticmethod
    async def get_usages(db: AsyncSession, conversation_id: int):
        return (await db.scalars(select(Usage).where(Usage.conversation_id == conversation_id))).all()

    @staticmethod
    async def get_costs_by_conversation_ids(
        db: AsyncSession,
        conversation_ids: list[int],
    ) -> dict[int, tuple[Decimal, Decimal]]:
        """一次查出多个会话的 LLM / TTS 花费，避免逐会话查询。"""
        if not conversation_ids:
            return {}

        llm_cost = func.coalesce(
            func.sum(case((Usage.type == "llm", Usage.cost), else_=0)),
            0,
        ).label("llm_cost")
        tts_cost = func.coalesce(
            func.sum(case((Usage.type == "tts", Usage.cost), else_=0)),
            0,
        ).label("tts_cost")

        rows = await db.execute(
            select(Usage.conversation_id, llm_cost, tts_cost)
            .where(Usage.conversation_id.in_(conversation_ids))
            .group_by(Usage.conversation_id)
        )

        return {
            row.conversation_id: (row.llm_cost, row.tts_cost)
            for row in rows
        }
