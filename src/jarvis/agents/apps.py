from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

from jarvis.core.agent import Agent
from jarvis.core.registry import best_match, normalize_entries
from jarvis.core.speech import SpeechIO
from jarvis.core.app_index import load_index


class AppsAgent(Agent):
    """Launches common apps via configurable mapping."""

    name = "apps"

    def can_handle(self, text: str) -> float:
        t = text.lower().strip()
        if any(t.startswith(p) for p in ["open ", "launch ", "start "]):
            return 0.75
        if "open" in t and any(k in t for k in ["chrome", "browser", "brave", "vscode", "code", "spotify", "whatsapp", "discord"]):
            return 0.6

        # If the utterance itself matches a configured app name/alias, treat it as an implicit "open".
        apps_raw = getattr(self.config, "apps", {}) or {}
        entries = normalize_entries(apps_raw if isinstance(apps_raw, dict) else {})
        if entries:
            utter = t
            for e in entries:
                if utter == e.name.lower():
                    return 0.7
                for a in (e.aliases or []):
                    if utter == a.lower():
                        return 0.7
        return 0.0

    def handle(self, text: str, speech: SpeechIO) -> bool:
        target = self._extract_target(text)
        if not target:
            speech.say("Which app should I open?")
            target = speech.listen_once(timeout_seconds=6)

        target = (target or "").strip().lower()
        if not target:
            return False

        apps_raw = getattr(self.config, "apps", {}) or {}

        # Merge in discovered apps index if present.
        discovered: dict[str, object] = {}
        try:
            index_path = Path(getattr(self.config, "apps_index_path", "apps_index.json"))
            discovered = load_index(index_path)
        except Exception:
            discovered = {}

        merged: dict[str, object] = {}
        if isinstance(discovered, dict):
            merged.update(discovered)
        if isinstance(apps_raw, dict):
            # User config wins on name collisions.
            merged.update(apps_raw)

        entries = normalize_entries(merged)

        # Treat "browser" as Brave if Brave exists.
        extra_aliases = {"browser": "brave"}

        chosen = best_match(target, entries, extra_aliases=extra_aliases)
        if chosen:
            self._launch(chosen.cmd)
            speech.say(f"Opening {chosen.name}.")
            return True

        # Fallback: try Windows start by name
        try:
            subprocess.Popen(["cmd", "/c", "start", "", target], shell=False)
            speech.say(f"Opening {target}.")
            return True
        except Exception:
            return False

    def _extract_target(self, text: str) -> str:
        t = text.strip()
        t = re.sub(r"^(please\s+)?(open|launch|start)\s+", "", t, flags=re.I)
        return t.strip()

    def _launch(self, cmd: str) -> None:
        p = Path(cmd)
        if p.exists():
            os.startfile(str(p))
            return
        # Otherwise treat as command
        subprocess.Popen(cmd, shell=True)
