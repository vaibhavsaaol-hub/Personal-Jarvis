from __future__ import annotations

import re
import time

import pyautogui
import win32clipboard  # type: ignore
import win32con  # type: ignore

from jarvis.core.agent import Agent
from jarvis.core.speech import SpeechIO


class ClipboardTypingAgent(Agent):
    """Clipboard + voice typing into the active window."""

    name = "typing"

    def can_handle(self, text: str) -> float:
        t = text.lower().strip()
        if t.startswith("type ") or t.startswith("write "):
            return 0.8
        if t.startswith("copy ") or "copy to clipboard" in t:
            return 0.75
        if "paste" in t and "clipboard" in t:
            return 0.5
        return 0.0

    def handle(self, text: str, speech: SpeechIO) -> bool:
        t = text.strip()
        low = t.lower().strip()

        if low.startswith("copy ") or "copy to clipboard" in low:
            content = self._extract_after_copy(t)
            if not content:
                speech.say("What should I copy?")
                content = speech.listen_once(timeout_seconds=8)
            content = (content or "").strip()
            if not content:
                return False
            self._set_clipboard_text(content)
            speech.say("Copied.")
            return True

        if low.startswith("type ") or low.startswith("write "):
            content = self._extract_after_type(t)
            if not content:
                speech.say("What should I type?")
                content = speech.listen_once(timeout_seconds=10)
            content = (content or "").strip()
            if not content:
                return False

            # safety: confirm before injecting keystrokes
            if not speech.confirm("I will type into the current window.", self.config.safety.confirm_phrase):
                speech.say("Cancelled.")
                return True

            time.sleep(0.5)
            pyautogui.write(content, interval=0.01)
            speech.say("Typed.")
            return True

        if "paste" in low and "clipboard" in low:
            if not speech.confirm("I will paste into the current window.", self.config.safety.confirm_phrase):
                speech.say("Cancelled.")
                return True
            time.sleep(0.5)
            pyautogui.hotkey("ctrl", "v")
            speech.say("Pasted.")
            return True

        return False

    def _extract_after_copy(self, t: str) -> str:
        t = re.sub(r"^(please\s+)?copy(\s+to\s+clipboard)?\s+", "", t, flags=re.I)
        return t.strip()

    def _extract_after_type(self, t: str) -> str:
        t = re.sub(r"^(please\s+)?(type|write)\s+", "", t, flags=re.I)
        return t.strip()

    def _set_clipboard_text(self, text: str) -> None:
        win32clipboard.OpenClipboard()
        try:
            win32clipboard.EmptyClipboard()
            win32clipboard.SetClipboardText(text, win32con.CF_UNICODETEXT)
        finally:
            win32clipboard.CloseClipboard()
