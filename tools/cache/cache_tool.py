from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any


class ToolCache:
    """简单 JSON 文件缓存层。"""

    def __init__(self, cache_dir: str | Path | None = None) -> None:
        self.cache_dir = Path(cache_dir or Path.cwd() / "temp" / "cache").resolve()
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    def _cache_path(self, namespace: str) -> Path:
        return self.cache_dir / f"{namespace}.json"

    def _load(self, namespace: str) -> dict[str, Any]:
        path = self._cache_path(namespace)
        if not path.exists():
            return {}
        return json.loads(path.read_text(encoding="utf-8"))

    def _save(self, namespace: str, data: dict[str, Any]) -> None:
        self._cache_path(namespace).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    def get(self, namespace: str, key: str, default: Any = None) -> Any:
        return self._load(namespace).get(key, default)

    def set(self, namespace: str, key: str, value: Any) -> None:
        data = self._load(namespace)
        data[key] = value
        self._save(namespace, data)

    def delete(self, namespace: str, key: str) -> None:
        data = self._load(namespace)
        data.pop(key, None)
        self._save(namespace, data)

    def clear(self, namespace: str) -> None:
        self._save(namespace, {})


@dataclass(slots=True)
class RegionCache:
    cache: ToolCache
    namespace: str = "region_cache"

    def get_region(self, key: str):
        return self.cache.get(self.namespace, key)

    def set_region(self, key: str, region: tuple[int, int, int, int], *, hwnd: int | None = None) -> None:
        self.cache.set(self.namespace, key, {"region": list(region), "hwnd": hwnd})


@dataclass(slots=True)
class TemplateSearchCache:
    cache: ToolCache
    namespace: str = "template_search_cache"

    def get(self, key: str):
        return self.cache.get(self.namespace, key)

    def set(
        self,
        key: str,
        *,
        region: tuple[int, int, int, int] | None = None,
        scale: float | None = None,
        binary_mode: str | None = None,
    ) -> None:
        self.cache.set(
            self.namespace,
            key,
            {
                "region": list(region) if region is not None else None,
                "scale": scale,
                "binary_mode": binary_mode,
            },
        )


@dataclass(slots=True)
class OCRRegionCache:
    cache: ToolCache
    namespace: str = "ocr_region_cache"

    def get(self, key: str):
        return self.cache.get(self.namespace, key)

    def set(
        self,
        key: str,
        *,
        region: tuple[int, int, int, int] | None = None,
        resize_scale: float | None = None,
        binary_mode: str | None = None,
    ) -> None:
        self.cache.set(
            self.namespace,
            key,
            {
                "region": list(region) if region is not None else None,
                "resize_scale": resize_scale,
                "binary_mode": binary_mode,
            },
        )
