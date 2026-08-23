from __future__ import annotations

import json
import os
import re
from pathlib import Path

import yaml

from .models.config import GatewayConfig

_ENV_VAR_PATTERN = re.compile(r"\$\{(\w+)\}")


def _resolve_env_vars(value: str, strict: bool = False) -> str:
    def _replace(match: re.Match) -> str:
        env_var = match.group(1)
        resolved = os.environ.get(env_var, "")
        if not resolved and strict:
            msg = f"Environment variable '{env_var}' is not set"
            raise ValueError(msg)
        if not resolved:
            return match.group(0)
        return resolved

    return _ENV_VAR_PATTERN.sub(_replace, value)


def _deep_resolve_env_vars(obj: object) -> object:
    if isinstance(obj, str):
        return _resolve_env_vars(obj)
    if isinstance(obj, dict):
        return {k: _deep_resolve_env_vars(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_deep_resolve_env_vars(item) for item in obj]
    return obj


CONFIG_SEARCH_PATHS = [
    Path("./tproxy.yaml"),
    Path("./tproxy.json"),
    Path.home() / ".config" / "tproxy" / "config.yaml",
    Path("/etc/tproxy/config.yaml"),
]


def find_config_file(cli_path: str | None = None) -> Path | None:
    if cli_path:
        p = Path(cli_path)
        if p.exists():
            return p
        msg = f"Config file not found: {cli_path}"
        raise FileNotFoundError(msg)

    env_path = os.environ.get("TPROXY_CONFIG")
    if env_path:
        p = Path(env_path)
        if p.exists():
            return p
        msg = f"Config file not found: {env_path}"
        raise FileNotFoundError(msg)

    for search_path in CONFIG_SEARCH_PATHS:
        if search_path.exists():
            return search_path

    return None


def load_config(config_path: str | Path | None = None) -> GatewayConfig:
    if config_path is None:
        found = find_config_file()
        if found is None:
            msg = "No configuration file found. Create tproxy.yaml or specify --config"
            raise FileNotFoundError(msg)
        config_path = found

    if isinstance(config_path, str):
        config_path = Path(config_path)

    raw_text = config_path.read_text()

    if config_path.suffix in (".yaml", ".yml"):
        raw_data = yaml.safe_load(raw_text)
    elif config_path.suffix == ".json":
        raw_data = json.loads(raw_text)
    else:
        if raw_text.strip().startswith("{"):
            raw_data = json.loads(raw_text)
        else:
            raw_data = yaml.safe_load(raw_text)

    resolved = _deep_resolve_env_vars(raw_data)
    return GatewayConfig.model_validate(resolved)


def apply_env_overrides(config: GatewayConfig) -> GatewayConfig:
    host = os.environ.get("TPROXY_SERVER_HOST")
    port = os.environ.get("TPROXY_SERVER_PORT")

    if host or port:
        server = config.server
        if host:
            server.host = host
        if port:
            server.port = int(port)

    return config