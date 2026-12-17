from __future__ import annotations

import os
import random
from pathlib import Path

from jarvis.core.agent import Agent
from jarvis.core.speech import SpeechIO


_VIDEO_EXTS = {".mp4", ".mkv", ".avi", ".mov", ".wmv", ".webm"}


class MoviesAgent(Agent):
    name = "movies"

    def can_handle(self, text: str) -> float:
        t = text.lower()
        if "movie" in t or "watch" in t or "film" in t:
            return 0.8
        if "bored" in t and ("something" in t or "watch" in t):
            return 0.6
        return 0.0

    def handle(self, text: str, speech: SpeechIO) -> bool:
        dirs = [d for d in self.config.paths.movies_dirs if d]
        if not dirs:
            speech.say("No movie folders are configured.")
            return False

        videos: list[Path] = []
        for d in dirs:
            p = Path(d)
            if p.exists():
                videos.extend([x for x in p.rglob("*") if x.suffix.lower() in _VIDEO_EXTS and x.is_file()])

        if not videos:
            speech.say("I couldn't find any movies in your configured folders.")
            return False

        # If user asked for a specific title, best-effort match.
        title_hint = self._title_hint(text)
        if title_hint:
            scored = [(self._score_title(v.name, title_hint), v) for v in videos]
            scored.sort(key=lambda x: x[0], reverse=True)
            if scored[0][0] > 0:
                chosen = scored[0][1]
            else:
                chosen = random.choice(videos)
        else:
            chosen = random.choice(videos)

        os.startfile(str(chosen))
        speech.say(f"Opening {chosen.stem}.")
        return True

    def _title_hint(self, text: str) -> str:
        t = text.lower()
        for w in ["watch", "movie", "film", "play"]:
            t = t.replace(w, " ")
        t = " ".join(t.split()).strip()
        if len(t) < 3:
            return ""
        # If the command is generic ("i am bored"), don't treat as title.
        if any(k in t for k in ["bored", "something", "any", "random", "a movie"]):
            return ""
        return t

    def _score_title(self, filename: str, hint: str) -> int:
        a = filename.lower()
        b = hint.lower()
        score = 0
        for token in b.split():
            if token in a:
                score += 1
        return score
