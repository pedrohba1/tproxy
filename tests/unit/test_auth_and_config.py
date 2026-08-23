from __future__ import annotations

import pytest

from tproxy.auth import AuthService
from tproxy.config import _resolve_env_vars
from tproxy.models.config import VirtualKeyConfig


def test_resolve_env_vars_no_env_vars():
    result = _resolve_env_vars("hello world")
    assert result == "hello world"


def test_resolve_env_vars_with_env_var(monkeypatch):
    monkeypatch.setenv("TEST_VAR", "test_value")
    result = _resolve_env_vars("${TEST_VAR}")
    assert result == "test_value"


def test_resolve_env_vars_missing_env_var():
    result = _resolve_env_vars("${NONEXISTENT_VAR}")
    assert result == "${NONEXISTENT_VAR}"


def test_auth_service_authenticate_success():
    keys = [
        VirtualKeyConfig(key="sk-test-key", name="Test User", enabled=True),
    ]
    service = AuthService(keys)
    result = service.authenticate("sk-test-key")
    assert result.name == "Test User"


def test_auth_service_authenticate_disabled_key():
    keys = [
        VirtualKeyConfig(key="sk-disabled-key", name="Disabled User", enabled=False),
    ]
    service = AuthService(keys)
    with pytest.raises(Exception):
        service.authenticate("sk-disabled-key")


def test_auth_service_authenticate_invalid_key():
    keys = [
        VirtualKeyConfig(key="sk-test-key", name="Test User", enabled=True),
    ]
    service = AuthService(keys)
    with pytest.raises(Exception):
        service.authenticate("sk-invalid-key")