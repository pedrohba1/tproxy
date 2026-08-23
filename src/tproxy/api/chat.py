from __future__ import annotations

import time

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse

from ..auth import AuthService, VirtualKeyConfig
from ..models.config import ModelConfig
from ..models.request import ChatCompletionRequest
from ..models.response import (
    ChatCompletionResponse,
    ModelInfo,
    ModelListResponse,
)


def _get_model_capabilities(model: ModelConfig) -> list[str]:
    caps = []
    if "chat" in model.capabilities or "streaming" in model.capabilities:
        caps.append("chat")
    if "streaming" in model.capabilities:
        caps.append("streaming")
    if "embeddings" in model.capabilities:
        caps.append("embeddings")
    return list(set(caps)) or model.capabilities


def create_chat_router(auth_service: AuthService) -> APIRouter:
    from ..main import create_error_response
    from ..auth import create_auth_dependency

    verify_key = create_auth_dependency(auth_service)
    router = APIRouter()

    @router.post("/chat/completions", response_model=None)
    async def chat_completions(
        request: ChatCompletionRequest,
        http_request: Request,
        auth_key: VirtualKeyConfig = Depends(verify_key),
    ) -> ChatCompletionResponse | StreamingResponse:
        from ..main import create_error_response as cer
        router_obj = http_request.app.state.router
        logger = http_request.app.state.logger

        try:
            model_config, provider = router_obj.resolve_model(request.model)
        except ValueError as e:
            return cer(str(e), "invalid_request_error", "model_not_found", 404)

        auth_service.check_model_access(auth_key, request.model)

        if "chat" not in model_config.capabilities and "streaming" not in model_config.capabilities:
            return cer(
                f"Model '{request.model}' does not support chat completions",
                "invalid_request_error",
                "unsupported_operation",
                400,
            )

        messages = [{"role": m.role, "content": m.content} for m in request.messages]
        kwargs: dict = {}
        if request.temperature is not None:
            kwargs["temperature"] = request.temperature
        if request.max_tokens is not None:
            kwargs["max_tokens"] = request.max_tokens
        if request.top_p is not None:
            kwargs["top_p"] = request.top_p
        if request.stop is not None:
            kwargs["stop"] = request.stop

        start_time = time.monotonic()

        try:
            if request.stream:
                if "streaming" not in model_config.capabilities:
                    return cer(
                        f"Model '{request.model}' does not support streaming",
                        "invalid_request_error",
                        "unsupported_operation",
                        400,
                    )

                async def stream_generator():
                    try:
                        async for chunk in provider.stream(
                            messages, model_config.provider_model, **kwargs
                        ):
                            yield f"data: {chunk.model_dump_json()}\n\n"
                        yield "data: [DONE]\n\n"
                    except Exception as e:
                        import json
                        error_data = json.dumps({"error": {"message": str(e), "type": "api_error", "code": "provider_error"}})
                        yield f"data: {error_data}\n\n"

                    elapsed_ms = (time.monotonic() - start_time) * 1000
                    await logger.log_request(
                        model=request.model,
                        provider_id=provider.id,
                        status="success",
                        virtual_key=auth_key.key,
                        latency_ms=elapsed_ms,
                    )

                return StreamingResponse(
                    stream_generator(),
                    media_type="text/event-stream",
                    headers={"Cache-Control": "no-cache", "Connection": "keep-alive"},
                )

            result = await provider.complete(messages, model_config.provider_model, **kwargs)

            elapsed_ms = (time.monotonic() - start_time) * 1000

            cost = logger.calculate_cost(
                model_config,
                result.usage.prompt_tokens if result.usage else 0,
                result.usage.completion_tokens if result.usage else 0,
            )

            await logger.log_request(
                model=request.model,
                provider_id=provider.id,
                status="success",
                virtual_key=auth_key.key,
                prompt_tokens=result.usage.prompt_tokens if result.usage else None,
                completion_tokens=result.usage.completion_tokens if result.usage else None,
                total_tokens=result.usage.total_tokens if result.usage else None,
                cost_usd=cost,
                latency_ms=elapsed_ms,
            )

            result.model = request.model
            return result

        except Exception as e:
            elapsed_ms = (time.monotonic() - start_time) * 1000
            await logger.log_request(
                model=request.model,
                provider_id=provider.id,
                status="error",
                virtual_key=auth_key.key,
                latency_ms=elapsed_ms,
                error_type="provider_error",
            )
            return create_error_response(
                f"Provider '{provider.id}' error: {str(e)}",
                "api_error",
                "provider_error",
                502,
            )

    @router.get("/models")
    async def list_models(
        http_request: Request,
        auth_key: VirtualKeyConfig = Depends(verify_key),
    ) -> ModelListResponse:
        router_obj = http_request.app.state.router
        models = router_obj.list_models()
        return ModelListResponse(
            data=[
                ModelInfo(
                    id=m.id,
                    created=int(time.time()),
                    owned_by=m.provider_id,
                    capabilities=_get_model_capabilities(m),
                )
                for m in models
            ]
        )

    return router