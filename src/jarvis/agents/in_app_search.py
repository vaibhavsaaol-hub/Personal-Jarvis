from __future__ import annotations

import re
import time
import urllib.parse

import pyautogui

from jarvis.core.active_window import get_active_window
from jarvis.core.agent import Agent
from jarvis.core.speech import SpeechIO


class InAppSearchAgent(Agent):
    """Controls the active app/page for common actions (YouTube search, find-in-page)."""

    name = "in_app"

    def can_handle(self, text: str) -> float:
        t = text.lower()
        if "search" in t and ("on youtube" in t or "youtube dot com" in t or "youtube.com" in t):
            return 0.95
        if ("youtube music" in t or "yt music" in t) and ("search" in t or "play" in t):
            return 0.95
        if any(k in t for k in ["search in browser", "search in brave", "search in chrome", "search in edge"]):
            return 0.9
        if any(k in t for k in ["search here", "find on page", "find on this page", "search on this page"]):
            return 0.8
        if t.startswith("find "):
            return 0.6
        return 0.0

    def handle(self, text: str, speech: SpeechIO) -> bool:
        t = text.strip()

        win = get_active_window()
        title = (win.title.lower() if win else "")

        # 0) Search in browser (address bar search)
        m = re.search(r"search\s+for\s+(.+?)\s+in\s+(browser|brave|chrome|edge)", t, flags=re.I)
        if not m:
            m = re.search(r"search\s+in\s+(browser|brave|chrome|edge)\s+for\s+(.+)$", t, flags=re.I)
        if m:
            query = (m.group(1) if m.lastindex and m.lastindex >= 1 and "for" in m.group(0).lower() and m.group(1) else "")
            if not query and m.lastindex and m.lastindex >= 2:
                query = m.group(2)
            query = (query or "").strip().strip('"')
            if not query:
                return False
            self._focus_address_bar()
            self._type_and_enter(query)
            speech.say("Searching in browser.")
            return True

        # 1) YouTube search (works best when active tab/window is YouTube)
        m = re.search(
            r"search\s+(?:for\s+)?(.+?)\s+on\s+you\s*tube(?:\s+(?:dot\s+com|\.com))?\s*$",
            t,
            flags=re.I,
        )
        if not m:
            m = re.search(
                r"search\s+on\s+you\s*tube(?:\s+(?:dot\s+com|\.com))?\s+(?:for\s+)?(.+?)\s*$",
                t,
                flags=re.I,
            )
        if m:
            query = m.group(1).strip().strip('"')
            if not query:
                return False

            # If already on YouTube, use '/' to focus the search bar.
            if "youtube" in title:
                pyautogui.press("slash")
                time.sleep(0.08)
                pyautogui.write(query, interval=0.01)
                pyautogui.press("enter")
            else:
                url = "https://www.youtube.com/results?search_query=" + urllib.parse.quote_plus(query)
                self._focus_address_bar()
                self._type_and_enter(url)
            speech.say("Searching on YouTube.")
            return True

        # 1b) YouTube Music search/play
        m = re.search(r"(search\s+for|play)\s+(.+?)\s+on\s+(youtube\s+music|yt\s+music)", t, flags=re.I)
        if m:
            query = m.group(2).strip().strip('"')
            if not query:
                return False

            if "music.youtube" in title or "youtube music" in title:
                pyautogui.press("slash")
                time.sleep(0.08)
                pyautogui.write(query, interval=0.01)
                pyautogui.press("enter")
            else:
                url = "https://music.youtube.com/search?q=" + urllib.parse.quote_plus(query)
                self._focus_address_bar()
                self._type_and_enter(url)
            speech.say("Searching on YouTube Music.")
            return True

        # 2) Find on page / search within current app/page
        q = self._extract_find_query(t)
        if q:
            pyautogui.hotkey("ctrl", "f")
            time.sleep(0.1)
            pyautogui.write(q, interval=0.01)
            time.sleep(0.05)
            pyautogui.press("enter")
            speech.say("Searching here.")
            return True

        return False

    def _extract_find_query(self, t: str) -> str:
        low = t.lower().strip()
        if low.startswith("find "):
            return t[5:].strip().strip('"')

        m = re.search(r"(search\s+here|find\s+on\s+(this\s+)?page|search\s+on\s+(this\s+)?page)\s+for\s+(.+)$", t, flags=re.I)
        if m:
            return m.group(4).strip().strip('"')

        m = re.search(r"(search\s+here|find\s+on\s+(this\s+)?page|search\s+on\s+(this\s+)?page)\s+(.+)$", t, flags=re.I)
        if m:
            # last group is query
            return m.group(m.lastindex or 0).strip().strip('"')

        return ""

    def _focus_address_bar(self) -> None:
        pyautogui.hotkey("ctrl", "l")
        time.sleep(0.05)

    def _type_and_enter(self, text: str) -> None:
        pyautogui.write(text, interval=0.01)
        time.sleep(0.05)
        pyautogui.press("enter")
