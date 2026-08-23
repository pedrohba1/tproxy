from __future__ import annotations

import argparse
from contextlib import asynccontextmanager
from collections.abc import AsyncIterator

import uvicorn
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .auth import AuthService, create_auth_dependency
from .config import GatewayConfig, apply_env_overrides, load_config
from .db.session import init_db
from .models.response import ErrorResponse, ErrorResponseDetail


def create_error_response(message: str, error_type: str, code: str, status_code: int) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content=ErrorResponse(
            error=ErrorResponseDetail(message=message, type=error_type, code=code)
        ).model_dump(),
    )


def create_app(config: GatewayConfig) -> FastAPI:
    auth_service = AuthService(config.virtual_keys)
    auth_dependency = create_auth_dependency(auth_service)

    from .routing.router import Router
    from .logging import RequestLogger

    router_obj = Router(config)
    logger_obj = RequestLogger()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        await init_db()
        yield

    app = FastAPI(
        title="tproxy — LLM Gateway",
        description="OpenAI-compatible AI Gateway proxy",
        version="0.1.0",
        lifespan=lifespan,
    )

    app.state.config = config
    app.state.auth_service = auth_service
    app.state.auth_dependency = auth_dependency
    app.state.router = router_obj
    app.state.logger = logger_obj

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(Exception)
    async def generic_error_handler(request: Request, exc: Exception) -> JSONResponse:
        return create_error_response(
            message=str(exc),
            error_type="api_error",
            code="internal_error",
            status_code=500,
        )

    from .api.chat import create_chat_router
    from .api.usage import create_usage_router
    from .api.embeddings import create_embeddings_router

    chat_router = create_chat_router(auth_service)
    usage_router = create_usage_router(auth_service)
    embeddings_router = create_embeddings_router(auth_service)

    app.include_router(chat_router, prefix="/v1")
    app.include_router(usage_router, prefix="/v1")
    app.include_router(embeddings_router, prefix="/v1")

    @app.get("/health")
    async def health_check() -> dict:
        router = app.state.router
        provider_status = {}
        for provider in config.providers:
            try:
                healthy = await router.get_provider(provider.id).health_check()
                provider_status[provider.id] = "available" if healthy else "unavailable"
            except Exception:
                provider_status[provider.id] = "unavailable"
        return {"status": "healthy", "providers": provider_status}

    @app.post("/admin/reload")
    async def reload_config() -> dict:
        try:
            new_config = load_config(None)
            new_config = apply_env_overrides(new_config)
            new_auth = AuthService(new_config.virtual_keys)
            new_router = Router(new_config)
            app.state.config = new_config
            app.state.auth_service = new_auth
            app.state.auth_dependency = create_auth_dependency(new_auth)
            app.state.router = new_router
            return {"status": "reloaded"}
        except Exception as e:
            return create_error_response(
                f"Failed to reload config: {str(e)}",
                "api_error",
                "config_error",
                500,
            )

    return app


def cli() -> None:
    parser = argparse.ArgumentParser(description="tproxy — LLM Gateway")
    subparsers = parser.add_subparsers(dest="command")

    serve_parser = subparsers.add_parser("serve", help="Start the gateway server")
    serve_parser.add_argument("--config", "-c", help="Path to config file", default=None)
    serve_parser.add_argument("--host", help="Host to bind to", default=None)
    serve_parser.add_argument("--port", "-p", help="Port to bind to", type=int, default=None)

    args = parser.parse_args()

    if args.command == "serve":
        config = load_config(args.config)
        config = apply_env_overrides(config)

        host = args.host or config.server.host
        port = args.port or config.server.port

        app = create_app(config)
        uvicorn.run(app, host=host, port=port)
    else:
        parser.print_help()


if __name__ == "__main__":
    cli()