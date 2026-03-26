from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(slots=True)
class BrowserLaunchConfig:
    executable_path: str
    user_data_dir: str
    cache_dir: str
    arguments: list[str] = field(default_factory=list)


class DrissionPageBrowserTool:
    """Reusable DrissionPage launcher wrapper."""

    def build_options(self, config: BrowserLaunchConfig):
        from DrissionPage import ChromiumOptions

        options = ChromiumOptions()
        options.set_browser_path(config.executable_path)
        options.set_user_data_path(config.user_data_dir)
        options.set_cache_path(config.cache_dir)
        for arg in config.arguments:
            options.set_argument(arg)
        return options
