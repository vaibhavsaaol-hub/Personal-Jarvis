from __future__ import annotations

import re
import urllib.parse
import webbrowser

from jarvis.core.agent import Agent
from jarvis.core.speech import SpeechIO


class WebSearchAgent(Agent):
    name = "web_search"

    _TLD_RE = re.compile(r"^[a-z0-9][a-z0-9\-\.]*\.[a-z]{2,}(?:/.*)?$", re.I)

    def can_handle(self, text: str) -> float:
        t = text.lower().strip()
        if any(k in t for k in ["search", "google", "find", "look up"]):
            return 0.8
        if t.startswith("what is ") or t.startswith("who is ") or t.startswith("how to "):
            return 0.4
        return 0.0

    def handle(self, text: str, speech: SpeechIO) -> bool:
        yt_query = self._extract_youtube_query(text)
        if yt_query:
            url = "https://www.youtube.com/results?search_query=" + urllib.parse.quote_plus(yt_query)
            webbrowser.open(url)
            speech.say(f"Searching YouTube for {yt_query}.")
            return True

        query = self._extract_query(text)
        if not query:
            speech.say("What should I search for?")
            query = speech.listen_once(timeout_seconds=6)

        query = (query or "").strip()
        if not query:
            return False

        qnorm = self._normalize(query)
        if self._looks_like_url_or_domain(qnorm):
            url = qnorm
            if url.startswith("www."):
                url = "https://" + url
            elif self._TLD_RE.match(url) and not (url.startswith("http://") or url.startswith("https://")):
                url = "https://" + url
            webbrowser.open(url)
            speech.say("Opening website.")
            return True

        url = "https://www.google.com/search?q=" + urllib.parse.quote_plus(query)
        webbrowser.open(url)
        speech.say(f"Searching for {query}.")
        return True

    def _extract_youtube_query(self, text: str) -> str:
        t = text.strip()
        # Accept common phrasings and spoken TLDs.
        # - "search silver on youtube"
        # - "search for silver on youtube dot com"
        # - "search on youtube for silver"
        m = re.search(
            r"^\s*(?:please\s+)?search\s+(?:for\s+)?(.+?)\s+(?:on|in)\s+you\s*tube(?:\s+(?:dot\s+com|\.com))?\s*$",
            t,
            flags=re.I,
        )
        if m:
            return (m.group(1) or "").strip().strip('"')

        m = re.search(
            r"^\s*(?:please\s+)?search\s+(?:on|in)\s+you\s*tube(?:\s+(?:dot\s+com|\.com))?\s+(?:for\s+)?(.+?)\s*$",
            t,
            flags=re.I,
        )
        if m:
            return (m.group(1) or "").strip().strip('"')

        m = re.search(r"^\s*(?:please\s+)?you\s*tube\s+search\s+(.+?)\s*$", t, flags=re.I)
        if m:
            return (m.group(1) or "").strip().strip('"')

        return ""

    def _extract_query(self, text: str) -> str:
        t = text.strip()
        t = re.sub(r"^(please\s+)?(search|google|find|look\s+up)\s+", "", t, flags=re.I)
        t = re.sub(r"^for\s+", "", t, flags=re.I)
        return t

    def _normalize(self, t: str) -> str:
        s = t.strip().lower()
        s = re.sub(r"\s+dot\s+", ".", s)
        s = s.strip().strip(".,;:")
        return s

    def _looks_like_url_or_domain(self, t: str) -> bool:
        if t.startswith("http://") or t.startswith("https://"):
            return True
        if t.startswith("www."):
            return True
        return bool(self._TLD_RE.match(t))
