from __future__ import annotations

import os
import re
from datetime import datetime
from pathlib import Path

from jarvis.core.agent import Agent
from jarvis.core.speech import SpeechIO


class ScreenshotAgent(Agent):
    """Takes a screenshot and saves it."""

    name = "screenshot"

    def can_handle(self, text: str) -> float:
        t = text.lower()
        if any(k in t for k in ["screenshot", "screen shot", "take a screenshot", "capture screen"]):
            return 0.9
        return 0.0

    def handle(self, text: str, speech: SpeechIO) -> bool:
        try:
            from PIL import ImageGrab  # type: ignore
        except Exception:
            speech.say("Screenshot support is not available. Install Pillow.")
            return True

        out_dir = Path(getattr(self.config, "screenshots_dir", str(Path.home() / "Pictures" / "Jarvis")))
        out_dir.mkdir(parents=True, exist_ok=True)

        ts = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        name = self._extract_name(text)
        fname = f"screenshot_{ts}{'_' + name if name else ''}.png"
        path = out_dir / fname

        img = ImageGrab.grab(all_screens=True)
        img.save(path)

        os.startfile(str(path))
        speech.say("Screenshot saved.")
        return True

    def _extract_name(self, text: str) -> str:
        t = text.strip()
        m = re.search(r"(?:named|name it)\s+(.+)$", t, flags=re.I)
        if not m:
            return ""
        raw = m.group(1).strip().lower()
        raw = re.sub(r"[^a-z0-9_-]+", "_", raw)
        return raw[:40]
