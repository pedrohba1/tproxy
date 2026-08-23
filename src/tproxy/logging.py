from __future__ import annotations

import time
import uuid
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from .db.models import RequestLog
from .db.session import get_session_factory


class RequestLogger:
    async def log_request(
        self,
        model: str,
        provider_id: str,
        status: str,
        virtual_key: str | None = None,
        prompt_tokens: int | None = None,
        completion_tokens: int | None = None,
        total_tokens: int | None = None,
        cost_usd: float | None = None,
        latency_ms: float | None = None,
        error_type: str | None = None,
        fallback_used: bool = False,
        original_model: str | None = None,
    ) -> None:
        session_factory = get_session_factory()
        async with session_factory() as session:
            log_entry = RequestLog(
                id=str(uuid.uuid4()),
                virtual_key=virtual_key,
                model=model,
                provider_id=provider_id,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                total_tokens=total_tokens,
                cost_usd=cost_usd,
                latency_ms=latency_ms,
                status=status,
                error_type=error_type,
                fallback_used=fallback_used,
                original_model=original_model,
                created_at=datetime.now(timezone.utc),
            )
            session.add(log_entry)
            await session.commit()

    @staticmethod
    def calculate_cost(
        model_config: object,
        prompt_tokens: int,
        completion_tokens: int,
    ) -> float | None:
        from .models.config import ModelConfig
        if not isinstance(model_config, ModelConfig):
            return None
        if model_config.input_price_per_1m is None or model_config.output_price_per_1m is None:
            return None
        input_cost = (prompt_tokens / 1_000_000) * model_config.input_price_per_1m
        output_cost = (completion_tokens / 1_000_000) * model_config.output_price_per_1m
        return round(input_cost + output_cost, 6)