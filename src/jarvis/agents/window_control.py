from __future__ import annotations

import re

import win32con  # type: ignore
import win32gui  # type: ignore

from jarvis.core.agent import Agent
from jarvis.core.speech import SpeechIO


class WindowControlAgent(Agent):
    """Controls the active window (minimize/maximize/close)."""

    name = "window"

    def can_handle(self, text: str) -> float:
        t = text.lower()
        if any(k in t for k in ["minimize", "maximize", "restore window", "close window"]):
            return 0.85
        return 0.0

    def handle(self, text: str, speech: SpeechIO) -> bool:
        t = text.lower().strip()
        hwnd = win32gui.GetForegroundWindow()
        if not hwnd:
            return False

        if "minimize" in t:
            win32gui.ShowWindow(hwnd, win32con.SW_MINIMIZE)
            speech.say("Minimized.")
            return True

        if "maximize" in t:
            win32gui.ShowWindow(hwnd, win32con.SW_MAXIMIZE)
            speech.say("Maximized.")
            return True

        if "restore" in t:
            win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
            speech.say("Restored.")
            return True

        if "close" in t and "window" in t:
            # closing can lose unsaved work -> confirm
            if not speech.confirm("I will close the active window.", self.config.safety.confirm_phrase):
                speech.say("Cancelled.")
                return True
            win32gui.PostMessage(hwnd, win32con.WM_CLOSE, 0, 0)
            speech.say("Closed.")
            return True

        # also allow: "close"
        if re.fullmatch(r"close", t):
            if not speech.confirm("I will close the active window.", self.config.safety.confirm_phrase):
                speech.say("Cancelled.")
                return True
            win32gui.PostMessage(hwnd, win32con.WM_CLOSE, 0, 0)
            speech.say("Closed.")
            return True

        return False
