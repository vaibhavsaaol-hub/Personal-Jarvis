from __future__ import annotations

import os
import re
from pathlib import Path

from jarvis.core.agent import Agent
from jarvis.core.speech import SpeechIO


class FileOpsAgent(Agent):
    name = "file_ops"

    def can_handle(self, text: str) -> float:
        t = text.lower()
        if any(k in t for k in ["delete", "remove", "erase"]):
            return 0.9
        if any(k in t for k in ["open file", "open folder", "open "]):
            return 0.2
        return 0.0

    def handle(self, text: str, speech: SpeechIO) -> bool:
        t = text.strip()

        if re.search(r"\b(delete|remove|erase)\b", t, flags=re.I):
            target = self._extract_path(t)
            if not target:
                speech.say("Tell me the full path to delete.")
                target = speech.listen_once(timeout_seconds=8)

            target = (target or "").strip().strip('"')
            if not target:
                return False

            path = Path(target)
            if not path.exists():
                speech.say("That path does not exist.")
                return True

            if self.config.safety.require_confirmation_for_delete:
                ok = speech.confirm(
                    prompt=f"I will delete {path.name}.",
                    confirm_phrase=self.config.safety.confirm_phrase,
                )
                if not ok:
                    speech.say("Cancelled.")
                    return True

            # Delete
            try:
                if path.is_dir():
                    # Only allow deleting empty dirs in MVP
                    path.rmdir()
                else:
                    path.unlink()
                speech.say("Deleted.")
            except OSError:
                speech.say("I couldn't delete that. It may be in use or not empty.")
            return True

        # Non-destructive: open path
        if t.lower().startswith("open "):
            p = self._extract_path(t)
            if not p:
                return False
            p = p.strip().strip('"')
            path = Path(p)
            if not path.exists():
                speech.say("That path does not exist.")
                return True
            os.startfile(str(path))
            speech.say("Opened.")
            return True

        return False

    def _extract_path(self, text: str) -> str:
        # naive: if it contains something like C:\... or D:\...
        m = re.search(r"([a-zA-Z]:\\[^\n]+)$", text)
        if m:
            return m.group(1).strip()
        m = re.search(r"([a-zA-Z]:/[^\n]+)$", text)
        if m:
            return m.group(1).strip()
        return ""
