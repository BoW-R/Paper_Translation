from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(slots=True)
class EngineConfig:
    engine_id: str
    display_name: str
    provider: str
    model: str = ""
    endpoint: str = ""
    base_url: str = ""

    # Prefer env vars for secrets. Inline fields are kept for compatibility.
    api_key_env: str = ""
    api_secret_env: str = ""
    api_key: str = ""
    api_secret: str = ""

    auth_header: str = "Authorization"
    auth_prefix: str = "Bearer "
    source_lang_field: str = "source_lang"
    target_lang_field: str = "target_lang"
    text_field: str = "text"
    temperature_field: str = "temperature"


def _default_engines_file() -> Path:
    project_root = Path(__file__).resolve().parent.parent
    return project_root / "engines.json"


def load_engine_configs(path: str | None = None) -> dict[str, EngineConfig]:
    engines_path = Path(path) if path else _default_engines_file()
    if not engines_path.exists():
        raise FileNotFoundError(f"Engine config file not found: {engines_path}")

    data: dict[str, Any] = json.loads(engines_path.read_text(encoding="utf-8"))
    raw_engines = data.get("engines", [])
    configs: dict[str, EngineConfig] = {}

    for item in raw_engines:
        cfg = EngineConfig(
            engine_id=str(item["engine_id"]),
            display_name=str(item.get("display_name", item["engine_id"])),
            provider=str(item["provider"]),
            model=str(item.get("model", "")),
            endpoint=str(item.get("endpoint", "")),
            base_url=str(item.get("base_url", "")),
            api_key_env=str(item.get("api_key_env", "")),
            api_secret_env=str(item.get("api_secret_env", "")),
            api_key=str(item.get("api_key", "")),
            api_secret=str(item.get("api_secret", "")),
            auth_header=str(item.get("auth_header", "Authorization")),
            auth_prefix=str(item.get("auth_prefix", "Bearer ")),
            source_lang_field=str(item.get("source_lang_field", "source_lang")),
            target_lang_field=str(item.get("target_lang_field", "target_lang")),
            text_field=str(item.get("text_field", "text")),
            temperature_field=str(item.get("temperature_field", "temperature")),
        )
        configs[cfg.engine_id] = cfg

    if not configs:
        raise ValueError("No engines found in engines.json")

    return configs
