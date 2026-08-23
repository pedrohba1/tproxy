from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from tproxy.config import GatewayConfig, ProviderConfig, ModelConfig, VirtualKeyConfig
from tproxy.main import create_app


@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
def test_config() -> GatewayConfig:
    return GatewayConfig(
        server={"host": "0.0.0.0", "port": 8000},
        providers=[
            ProviderConfig(
                id="openai",
                type="openai",
                name="OpenAI",
                base_url="https://api.openai.com/v1",
                api_key="sk-test-openai-key",
                timeout_seconds=30.0,
            ),
            ProviderConfig(
                id="anthropic",
                type="anthropic",
                name="Anthropic",
                base_url="https://api.anthropic.com/v1",
                api_key="sk-test-anthropic-key",
                timeout_seconds=30.0,
            ),
        ],
        models=[
            ModelConfig(
                id="openai/gpt-4o",
                provider_id="openai",
                provider_model="gpt-4o",
                capabilities=["chat", "streaming"],
                input_price_per_1m=2.50,
                output_price_per_1m=10.00,
            ),
            ModelConfig(
                id="anthropic/claude-sonnet-4-20250514",
                provider_id="anthropic",
                provider_model="claude-sonnet-4-20250514",
                capabilities=["chat", "streaming"],
                input_price_per_1m=3.00,
                output_price_per_1m=15.00,
            ),
            ModelConfig(
                id="openai/text-embedding-3-small",
                provider_id="openai",
                provider_model="text-embedding-3-small",
                capabilities=["embeddings"],
                input_price_per_1m=0.02,
            ),
        ],
        virtual_keys=[
            VirtualKeyConfig(key="sk-virtual-test-alice", name="Alice", enabled=True),
            VirtualKeyConfig(
                key="sk-virtual-test-bob",
                name="Bob",
                enabled=True,
                allowed_models=["openai/gpt-4o"],
            ),
            VirtualKeyConfig(key="sk-virtual-test-disabled", name="Disabled", enabled=False),
        ],
        fallbacks=[],
        default_provider="openai",
    )


@pytest_asyncio.fixture
async def client(test_config: GatewayConfig) -> AsyncIterator[AsyncClient]:
    app = create_app(test_config)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


@pytest.fixture
def auth_headers() -> dict[str, str]:
    return {"Authorization": "Bearer sk-virtual-test-alice"}


@pytest.fixture
def auth_headers_bob() -> dict[str, str]:
    return {"Authorization": "Bearer sk-virtual-test-bob"}