from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, Query, Request

from ..auth import AuthService, VirtualKeyConfig
from ..db.models import RequestLog
from ..db.session import get_session_factory
from ..models.response import UsageByModel, UsageResponse


def create_usage_router(auth_service: AuthService) -> APIRouter:
    from ..auth import create_auth_dependency

    verify_key = create_auth_dependency(auth_service)
    router = APIRouter()

    @router.get("/usage")
    async def get_usage(
        http_request: Request,
        virtual_key: str | None = Query(None),
        model: str | None = Query(None),
        start_time: datetime | None = Query(None),
        end_time: datetime | None = Query(None),
        auth_key: VirtualKeyConfig = Depends(verify_key),
    ) -> UsageResponse:
        session_factory = get_session_factory()

        async with session_factory() as session:
            from sqlalchemy import select

            query = select(RequestLog)

            if virtual_key is not None:
                query = query.where(RequestLog.virtual_key == virtual_key)
            if model is not None:
                query = query.where(RequestLog.model == model)
            if start_time is not None:
                query = query.where(RequestLog.created_at >= start_time)
            if end_time is not None:
                query = query.where(RequestLog.created_at <= end_time)

            result = await session.execute(query)
            logs = result.scalars().all()

        total_requests = len(logs)
        total_prompt_tokens = sum(l.prompt_tokens or 0 for l in logs)
        total_completion_tokens = sum(l.completion_tokens or 0 for l in logs)
        total_tokens = sum(l.total_tokens or 0 for l in logs)
        total_cost_usd = sum(l.cost_usd or 0.0 for l in logs)

        by_model: dict[str, UsageByModel] = {}
        for log in logs:
            if log.model not in by_model:
                by_model[log.model] = UsageByModel(
                    requests=0,
                    prompt_tokens=0,
                    completion_tokens=0,
                    total_tokens=0,
                    cost_usd=0.0,
                )
            entry = by_model[log.model]
            entry.requests += 1
            entry.prompt_tokens += log.prompt_tokens or 0
            entry.completion_tokens += log.completion_tokens or 0
            entry.total_tokens += log.total_tokens or 0
            entry.cost_usd += log.cost_usd or 0.0

        time_range = None
        if start_time or end_time:
            time_range = {
                "start": start_time.isoformat() if start_time else None,
                "end": end_time.isoformat() if end_time else None,
            }

        return UsageResponse(
            total_requests=total_requests,
            total_prompt_tokens=total_prompt_tokens,
            total_completion_tokens=total_completion_tokens,
            total_tokens=total_tokens,
            total_cost_usd=round(total_cost_usd, 6),
            by_model=by_model,
            time_range=time_range,
        )

    return router