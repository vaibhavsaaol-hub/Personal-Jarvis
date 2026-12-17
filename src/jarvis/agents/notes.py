from __future__ import annotations

from datetime import datetime
from pathlib import Path

from jarvis.core.agent import Agent
from jarvis.core.speech import SpeechIO


class NotesAgent(Agent):
    name = "notes"

    def can_handle(self, text: str) -> float:
        t = text.lower().strip()
        if t.startswith("note ") or t.startswith("take a note") or "remember" in t:
            return 0.8
        return 0.0

    def handle(self, text: str, speech: SpeechIO) -> bool:
        content = self._extract_content(text)
        if not content:
            speech.say("What should I write?")
            content = speech.listen_once(timeout_seconds=8)

        content = (content or "").strip()
        if not content:
            return False

        notes_dir = Path(getattr(self.config, "notes_dir", "notes"))
        notes_dir.mkdir(parents=True, exist_ok=True)

        ts = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        path = notes_dir / f"note_{ts}.txt"
        path.write_text(content + "\n", encoding="utf-8")

        speech.say("Noted.")
        return True

    def _extract_content(self, text: str) -> str:
        t = text.strip()
        lowered = t.lower()
        if lowered.startswith("note "):
            return t[5:].strip()
        if lowered.startswith("take a note"):
            return t[len("take a note") :].strip(" :,-")
        if "remember" in lowered:
            # crude: keep everything after remember
            idx = lowered.find("remember")
            return t[idx + len("remember") :].strip(" :,-")
        return ""
