from __future__ import annotations

import re
import time

import pyautogui

from jarvis.core.active_window import get_active_window
from jarvis.core.agent import Agent
from jarvis.core.speech import SpeechIO


class VSCodeControlAgent(Agent):
    """VS Code controls (search/open file/command palette) for the active VS Code window."""

    name = "vscode"

    def can_handle(self, text: str) -> float:
        t = text.lower().strip()
        if "vscode" in t or "vs code" in t or "visual studio code" in t:
            if any(k in t for k in ["search", "find", "open file", "command palette", "run command"]):
                return 0.9
            return 0.6

        if any(k in t for k in ["search in code", "search in vs code", "open file in code", "open file in vs code"]):
            return 0.85

        return 0.0

    def handle(self, text: str, speech: SpeechIO) -> bool:
        win = get_active_window()
        if not win:
            return False

        # Ensure we're targeting VS Code
        if "code.exe" not in (win.process_name or "").lower():
            return False

        t = text.strip()
        low = t.lower()

        # Command palette
        if "command palette" in low or "run command" in low:
            pyautogui.hotkey("ctrl", "shift", "p")
            speech.say("Command palette.")
            return True

        # Open file by name (Ctrl+P)
        m = re.search(r"open\s+file\s+(.+)$", t, flags=re.I)
        if m:
            name = m.group(1).strip().strip('"')
            if not name:
                return False
            pyautogui.hotkey("ctrl", "p")
            time.sleep(0.1)
            pyautogui.write(name, interval=0.01)
            time.sleep(0.05)
            pyautogui.press("enter")
            speech.say("Opening file.")
            return True

        # Search in files (Ctrl+Shift+F)
        m = re.search(r"(search|find)\s+(in\s+)?(vs\s+code|vscode|code)\s+for\s+(.+)$", t, flags=re.I)
        if not m:
            m = re.search(r"(search|find)\s+for\s+(.+?)\s+in\s+(vs\s+code|vscode|code)$", t, flags=re.I)
        if m:
            query = (m.group(4) if m.lastindex and m.lastindex >= 4 else "")
            if not query and m.lastindex and m.lastindex >= 2:
                query = m.group(2)
            query = (query or "").strip().strip('"')
            if not query:
                return False

            pyautogui.hotkey("ctrl", "shift", "f")
            time.sleep(0.12)
            pyautogui.write(query, interval=0.01)
            time.sleep(0.05)
            pyautogui.press("enter")
            speech.say("Searching.")
            return True

        return False
