from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml


class ConfigTool:
    """YAML 配置加载与合并工具。"""

    def load_yaml(self, path: str | Path) -> dict[str, Any]:
        target_path = Path(path).expanduser().resolve()
        if not target_path.exists():
            return {}
        data = yaml.safe_load(target_path.read_text(encoding="utf-8"))
        return data or {}

    def save_yaml(self, path: str | Path, data: dict[str, Any]) -> Path:
        target_path = Path(path).expanduser().resolve()
        target_path.parent.mkdir(parents=True, exist_ok=True)
        target_path.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")
        return target_path

    def deep_merge(self, base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
        result = dict(base)
        for key, value in override.items():
            if isinstance(value, dict) and isinstance(result.get(key), dict):
                result[key] = self.deep_merge(result[key], value)
            else:
                result[key] = value
        return result

    def load_env_config(self, base_path: str | Path, env: str | None = None) -> dict[str, Any]:
        base_file = Path(base_path).expanduser().resolve()
        config = self.load_yaml(base_file)
        if env:
            env_file = base_file.with_name(f"{base_file.stem}.{env}{base_file.suffix}")
            config = self.deep_merge(config, self.load_yaml(env_file))
        return config
