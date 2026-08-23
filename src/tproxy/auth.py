from __future__ import annotations

import hmac

from fastapi import Depends, HTTPException, Request

from .models.config import VirtualKeyConfig


class AuthService:
    def __init__(self, virtual_keys: list[VirtualKeyConfig]) -> None:
        self._keys: dict[str, VirtualKeyConfig] = {vk.key: vk for vk in virtual_keys}

    def authenticate(self, api_key: str) -> VirtualKeyConfig:
        for key, config in self._keys.items():
            if hmac.compare_digest(api_key, key) and config.enabled:
                return config
        raise HTTPException(
            status_code=401,
            detail={
                "error": {
                    "message": "Invalid API key",
                    "type": "authentication_error",
                    "code": "invalid_key",
                }
            },
        )

    def check_model_access(self, virtual_key: VirtualKeyConfig, model_id: str) -> None:
        if not virtual_key.allowed_models:
            return
        if model_id not in virtual_key.allowed_models:
            raise HTTPException(
                status_code=403,
                detail={
                    "error": {
                        "message": f"Model '{model_id}' is not allowed for this key",
                        "type": "authentication_error",
                        "code": "model_not_allowed",
                    }
                },
            )


def extract_bearer_token(request: Request) -> str | None:
    auth_header = request.headers.get("authorization", "")
    if auth_header.lower().startswith("bearer "):
        return auth_header[7:].strip()
    return None


def create_auth_dependency(auth_service: AuthService):
    def verify_key(request: Request) -> VirtualKeyConfig:
        token = extract_bearer_token(request)
        if not token:
            raise HTTPException(
                status_code=401,
                detail={
                    "error": {
                        "message": "Missing API key",
                        "type": "authentication_error",
                        "code": "invalid_key",
                    }
                },
            )
        return auth_service.authenticate(token)

    return verify_key