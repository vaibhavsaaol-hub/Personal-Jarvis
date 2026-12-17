from __future__ import annotations

import re
from pathlib import Path

from jarvis.core.agent import Agent
from jarvis.core.audio import beep_success
from jarvis.core.app_index import default_scan_dirs, discover_apps, save_index
from jarvis.core.speech import SpeechIO


class RefreshAppsAgent(Agent):
    """Refreshes the discovered Windows app list (Start Menu/Desktop shortcuts)."""

    name = "refresh_apps"

    def can_handle(self, text: str) -> float:
        t = text.lower().strip()
        if any(k in t for k in ["refresh app", "refresh apps", "refresh application", "update app list", "scan apps", "scan applications", "refresh applist"]):
            return 0.95
        if re.search(r"\b(refresh|update|scan)\b.*\b(apps?|applications?|applist)\b", t):
            return 0.85
        return 0.0

    def handle(self, text: str, speech: SpeechIO) -> bool:
        index_path = Path(getattr(self.config, "apps_index_path", "apps_index.json"))

        scan_dirs = []
        cfg_dirs = getattr(self.config, "apps_scan_dirs", None)
        if isinstance(cfg_dirs, list) and cfg_dirs:
            scan_dirs = [Path(str(p)) for p in cfg_dirs]
        else:
            scan_dirs = default_scan_dirs()

        apps = discover_apps(scan_dirs)
        save_index(index_path, apps)
        self.log.info("apps_index_refreshed", count=len(apps), path=str(index_path))
        self.log.event("apps_index_refreshed", {"count": len(apps), "path": str(index_path)})

        beep_success()
        speech.say(f"App list refreshed. I found {len(apps)} apps.")
        return True
