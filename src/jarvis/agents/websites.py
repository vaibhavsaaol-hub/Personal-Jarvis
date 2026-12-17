from __future__ import annotations

import re
import webbrowser
from typing import cast

from jarvis.core.agent import Agent
from jarvis.core.speech import SpeechIO


_DEFAULT_SITES: dict[str, str] = {
    "youtube": "https://www.youtube.com/",
    "gmail": "https://mail.google.com/",
    "google": "https://www.google.com/",
    "netflix": "https://www.netflix.com/",
    "prime video": "https://www.primevideo.com/",
    "github": "https://github.com/",
}


class WebsitesAgent(Agent):
    name = "websites"

    _TLD_RE = re.compile(r"^[a-z0-9][a-z0-9\-\.]*\.[a-z]{2,}(?:/.*)?$", re.I)

    def can_handle(self, text: str) -> float:
        t = text.lower().strip()
        t_norm = re.sub(r"\byou\s+tube\b", "youtube", t)
        # If the user is explicitly searching, this is not a "bare domain" intent.
        # Avoid accidentally collapsing the whole sentence into a fake domain.
        if any(k in t_norm for k in ["search ", "google ", "find ", "look up "]):
            return 0.0

        # Direct domain/URL, even without an explicit "open" prefix.
        if self._looks_like_url_or_domain(t_norm):
            return 0.85

        if any(t_norm.startswith(p) for p in ["open ", "go to ", "visit "]):
            if any(k in t_norm for k in ["http://", "https://", "www."]):
                return 0.85
            if any(k in t_norm for k in _DEFAULT_SITES.keys()):
                return 0.9
            if "." in t_norm or " dot " in t_norm:
                return 0.65

        return 0.0

    def handle(self, text: str, speech: SpeechIO) -> bool:
        target = self._extract_target(text)
        if not target:
            return False

        sites = dict(_DEFAULT_SITES)
        cfg_sites = getattr(self.config, "sites", None)
        if isinstance(cfg_sites, dict):
            cfg_sites_typed = cast(dict[object, object], cfg_sites)
            for k, v in cfg_sites_typed.items():
                sites[str(k).lower()] = str(v)

        low = self._normalize_target(target)
        if low in sites:
            webbrowser.open(sites[low])
            speech.say(f"Opening {target}.")
            return True

        if low.startswith("http://") or low.startswith("https://"):
            webbrowser.open(low)
            speech.say("Opening website.")
            return True

        if low.startswith("www."):
            webbrowser.open("https://" + low)
            speech.say("Opening website.")
            return True

        # Bare domain like "youtube.com" or "music.youtube.com/search?q=..."
        if self._TLD_RE.match(low):
            webbrowser.open("https://" + low)
            speech.say("Opening website.")
            return True

        return False

    def _extract_target(self, text: str) -> str:
        t = text.strip()
        t = re.sub(r"^(please\s+)?(open|go\s+to|visit)\s+", "", t, flags=re.I)
        return t.strip()

    def _normalize_target(self, target: str) -> str:
        t = target.strip().lower()
        # Common split words in speech output.
        t = re.sub(r"\byou\s+tube\b", "youtube", t)
        # Common Vosk phrasing: "youtube dot com" -> "youtube.com"
        t = re.sub(r"\s+dot\s+", ".", t)
        # Only normalize separators; never remove all spaces (that creates fake domains).
        t = re.sub(r"\s*\.\s*", ".", t)
        return t.strip().strip(".,;:")

    def _looks_like_url_or_domain(self, t: str) -> bool:
        low = self._normalize_target(t)
        if low.startswith("http://") or low.startswith("https://"):
            return True
        if low.startswith("www."):
            return True
        return bool(self._TLD_RE.match(low))
