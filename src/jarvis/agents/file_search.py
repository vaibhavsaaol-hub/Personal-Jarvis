from __future__ import annotations

import os
import re
from pathlib import Path

from jarvis.core.agent import Agent
from jarvis.core.speech import SpeechIO


class FileSearchAgent(Agent):
    name = "file_search"

    def can_handle(self, text: str) -> float:
        t = text.lower()
        if any(k in t for k in ["find file", "search file", "locate file", "where is "]):
            return 0.85
        if t.startswith("find ") or t.startswith("locate "):
            return 0.55
        return 0.0

    def handle(self, text: str, speech: SpeechIO) -> bool:
        query = self._extract_query(text)
        if not query:
            speech.say("What file name should I search for?")
            query = speech.listen_once(timeout_seconds=8)

        query = (query or "").strip()
        if not query:
            return False

        roots = getattr(self.config, "search_roots", None)
        if not isinstance(roots, list) or not roots:
            roots = [str(Path.home())]

        match = self._find_first(query, [Path(r) for r in roots if r])
        if not match:
            speech.say("I couldn't find that file.")
            return True

        os.startfile(str(match))
        speech.say("Found it.")
        return True

    def _extract_query(self, text: str) -> str:
        t = text.strip()
        t = re.sub(r"^(please\s+)?(find|locate|search\s+for|search\s+file|find\s+file|where\s+is)\s+", "", t, flags=re.I)
        return t.strip().strip('"')

    def _find_first(self, query: str, roots: list[Path]) -> Path | None:
        q = query.lower()
        for root in roots:
            if not root.exists():
                continue
            # limit depth a bit for responsiveness
            for dirpath, dirnames, filenames in os.walk(root):
                for fn in filenames:
                    if q in fn.lower():
                        return Path(dirpath) / fn
                # avoid huge hidden/system directories
                dirnames[:] = [d for d in dirnames if d not in {".git", "node_modules", "Windows", "$Recycle.Bin"}]
        return None
