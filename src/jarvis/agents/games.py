from __future__ import annotations

import os
import re
from pathlib import Path
from typing import cast

from jarvis.core.agent import Agent
from jarvis.core.registry import LaunchEntry, best_match, normalize_entries, pick_random
from jarvis.core.speech import SpeechIO


_GAME_EXTS = {".lnk", ".url", ".exe"}


class GamesAgent(Agent):
    """Opens games by name/alias or picks one for you."""

    name = "games"

    def can_handle(self, text: str) -> float:
        t = text.lower().strip()
        if any(k in t for k in ["play a game", "open a game", "open game", "play game"]):
            return 0.9
        if t.startswith("play ") or t.startswith("open "):
            if any(k in t for k in ["game", "arc", "raiders"]):
                return 0.65
        if "i want to play" in t:
            return 0.75
        return 0.0

    def handle(self, text: str, speech: SpeechIO) -> bool:
        t = text.strip()
        low = t.lower()

        games_raw = getattr(self.config, "games", {}) or {}
        games_dict = cast(dict[str, object], games_raw if isinstance(games_raw, dict) else {})
        entries = normalize_entries(games_dict)

        # optional quick scan of configured dirs for shortcuts/exes
        entries.extend(self._scan_dirs(getattr(self.config, "games_dirs", []) or []))

        if not entries:
            speech.say("No games are configured.")
            return True

        target = self._extract_target(t)

        if not target or any(p in low for p in ["a game", "some game", "any game", "random"]):
            chosen = pick_random(entries)
            if not chosen:
                return False
            self._launch(chosen.cmd)
            speech.say(f"Opening {chosen.name}.")
            return True

        chosen = best_match(target, entries, extra_aliases=None)
        if not chosen:
            # If user said "play arc" but we only have "arc raiders"
            chosen = best_match(target + " game", entries, extra_aliases=None)

        if chosen:
            self._launch(chosen.cmd)
            speech.say(f"Opening {chosen.name}.")
            return True

        return False

    def _extract_target(self, text: str) -> str:
        t = text.strip()
        t = re.sub(r"^(please\s+)?(i\s+want\s+to\s+)?(play|open|launch|start)\s+", "", t, flags=re.I)
        t = re.sub(r"\b(game|the\s+game)\b", " ", t, flags=re.I)
        return " ".join(t.split()).strip().strip('"')

    def _scan_dirs(self, dirs: list[str]) -> list[LaunchEntry]:
        out: list[LaunchEntry] = []
        for d in dirs:
            p = Path(d)
            if not p.exists() or not p.is_dir():
                continue
            try:
                # keep it light: only top-level
                for child in list(p.iterdir())[:300]:
                    if not child.is_file():
                        continue
                    if child.suffix.lower() not in _GAME_EXTS:
                        continue
                    name = child.stem
                    out.append(LaunchEntry(name=name, cmd=str(child), aliases=tuple()))
            except Exception:
                continue
        return out

    def _launch(self, cmd: str) -> None:
        p = Path(cmd)
        if p.exists():
            os.startfile(str(p))
        else:
            os.system(cmd)
