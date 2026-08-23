# Configuration Contract: LLM Gateway

**Feature**: 001-litellm-gateway | **Date**: 2026-08-22

## Config File Format (YAML)

```yaml
server:
  host: "0.0.0.0"
  port: 8000

providers:
  - id: "openai"
    type: "openai"
    name: "OpenAI"
    base_url: "https://api.openai.com/v1"
    api_key: "${OPENAI_API_KEY}"
    timeout_seconds: 30.0

  - id: "anthropic"
    type: "anthropic"
    name: "Anthropic"
    base_url: "https://api.anthropic.com/v1"
    api_key: "${ANTHROPIC_API_KEY}"
    timeout_seconds: 30.0

  - id: "gemini"
    type: "gemini"
    name: "Google Gemini"
    base_url: "https://generativelanguage.googleapis.com/v1beta"
    api_key: "${GEMINI_API_KEY}"
    timeout_seconds: 30.0

  - id: "ollama"
    type: "openai_compatible"
    name: "Ollama Local"
    base_url: "http://localhost:11434/v1"
    api_key: "ollama"
    timeout_seconds: 60.0

models:
  - id: "openai/gpt-4o"
    provider_id: "openai"
    provider_model: "gpt-4o"
    capabilities: ["chat", "streaming"]
    input_price_per_1m: 2.50
    output_price_per_1m: 10.00

  - id: "openai/gpt-4o-mini"
    provider_id: "openai"
    provider_model: "gpt-4o-mini"
    capabilities: ["chat", "streaming"]
    input_price_per_1m: 0.15
    output_price_per_1m: 0.60

  - id: "anthropic/claude-sonnet-4-20250514"
    provider_id: "anthropic"
    provider_model: "claude-sonnet-4-20250514"
    capabilities: ["chat", "streaming"]
    input_price_per_1m: 3.00
    output_price_per_1m: 15.00

  - id: "gemini/gemini-2.5-pro"
    provider_id: "gemini"
    provider_model: "gemini-2.5-pro"
    capabilities: ["chat", "streaming"]
    input_price_per_1m: 1.25
    output_price_per_1m: 10.00

  - id: "openai/text-embedding-3-small"
    provider_id: "openai"
    provider_model: "text-embedding-3-small"
    capabilities: ["embeddings"]
    input_price_per_1m: 0.02

  - id: "ollama/llama3"
    provider_id: "ollama"
    provider_model: "llama3"
    capabilities: ["chat", "streaming"]

virtual_keys:
  - key: "sk-virtual-alice"
    name: "Alice"
    enabled: true
    metadata:
      team: "engineering"

  - key: "sk-virtual-bob"
    name: "Bob"
    enabled: true
    allowed_models: ["openai/gpt-4o", "anthropic/claude-sonnet-4-20250514"]
    metadata:
      team: "product"

fallbacks:
  - primary_model: "openai/gpt-4o"
    fallbacks: ["anthropic/claude-sonnet-4-20250514", "gemini/gemini-2.5-pro"]
    timeout_override: 45.0

  - primary_model: "anthropic/claude-sonnet-4-20250514"
    fallbacks: ["openai/gpt-4o"]

default_provider: "openai"
```

## Environment Variable Override

All config values can be overridden via environment variables using the prefix `TPROXY_` and double-underscore nesting:

| Environment Variable | Config Path | Example |
|---------------------|-----------|---------|
| `TPROXY_SERVER_HOST` | `server.host` | `"0.0.0.0"` |
| `TPROXY_SERVER_PORT` | `server.port` | `"8000"` |
| `OPENAI_API_KEY` | Provider API key (via `${...}` syntax) | `sk-...` |
| `ANTHROPIC_API_KEY` | Provider API key (via `${...}` syntax) | `sk-ant-...` |
| `GEMINI_API_KEY` | Provider API key (via `${...}` syntax) | `AIza...` |

Provider API keys in the config file use `${ENV_VAR}` syntax to reference environment variables, avoiding hardcoded secrets in config files.

## Config File Locations

The gateway loads config from the first found file:

1. `--config` CLI argument (explicit path)
2. `TPROXY_CONFIG` environment variable path
3. `./tproxy.yaml` (current directory)
4. `./tproxy.json` (current directory)
5. `~/.config/tproxy/config.yaml`
6. `/etc/tproxy/config.yaml`