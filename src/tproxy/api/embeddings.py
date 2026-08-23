from __future__ import annotations

from fastapi import APIRouter, Depends, Request

from ..auth import AuthService, VirtualKeyConfig
from ..models.request import EmbeddingRequest
from ..models.response import EmbeddingResponse


def create_embeddings_router(auth_service: AuthService) -> APIRouter:
    from ..main import create_error_response
    from ..auth import create_auth_dependency

    verify_key = create_auth_dependency(auth_service)
    router = APIRouter()

    @router.post("/embeddings")
    async def create_embedding(
        request: EmbeddingRequest,
        http_request: Request,
        auth_key: VirtualKeyConfig = Depends(verify_key),
    ) -> EmbeddingResponse:
        from ..main import create_error_response as cer

        router_obj = http_request.app.state.router

        try:
            model_config, provider = router_obj.resolve_model(request.model)
        except ValueError as e:
            return cer(str(e), "invalid_request_error", "model_not_found", 404)

        auth_service.check_model_access(auth_key, request.model)

        if "embeddings" not in model_config.capabilities:
            return cer(
                f"Model '{request.model}' does not support embeddings",
                "invalid_request_error",
                "unsupported_operation",
                400,
            )

        kwargs: dict = {}
        if request.encoding_format:
            kwargs["encoding_format"] = request.encoding_format

        try:
            result = await provider.embed(request.input, model_config.provider_model, **kwargs)
            result.model = request.model
            return result
        except ValueError as e:
            return cer(str(e), "invalid_request_error", "unsupported_operation", 400)
        except Exception as e:
            return cer(
                f"Provider '{provider.id}' error: {str(e)}",
                "api_error",
                "provider_error",
                502,
            )

    return router