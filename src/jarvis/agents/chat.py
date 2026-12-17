from __future__ import annotations

import re
from typing import Any

import requests

from jarvis.core.agent import Agent
from jarvis.core.audio import beep_success
from jarvis.core.llm import LLMClient, LLMConfig
from jarvis.core.speech import SpeechIO


class ChatAgent(Agent):
    """Answers general questions (internet via DuckDuckGo Instant Answer; optional local Ollama fallback)."""

    name = "chat"

    def can_handle(self, text: str) -> float:
        t = text.lower().strip()
        if any(t.startswith(p) for p in ["open ", "launch ", "start ", "delete ", "move ", "copy ", "paste ", "type "]):
            return 0.0

        if any(k in t for k in ["question", "doubt", "explain", "define", "meaning of", "who is", "what is", "how to", "why "]):
            return 0.55

        # Catch-all for direct questions (but keep low so other agents win)
        if t.endswith("?"):
            return 0.4

        return 0.0

    def handle(self, text: str, speech: SpeechIO) -> bool:
        question = self._normalize_question(text)
        if not question:
            return False

        # 1) Internet: DuckDuckGo Instant Answer (free, no API key)
        answer = self._duckduckgo_instant_answer(question)
        if answer:
            beep_success()
            speech.say(answer)
            return True

        # 2) Optional local fallback (Ollama) if configured
        cfg = getattr(self.config, "llm_router", None)
        if cfg is not None and bool(getattr(cfg, "enabled", False)) and str(getattr(cfg, "engine", "")).lower() == "ollama":
            llm = LLMClient(
                LLMConfig(
                    enabled=True,
                    engine=str(getattr(cfg, "engine", "ollama")),
                    base_url=str(getattr(cfg, "base_url", "http://127.0.0.1:11434")),
                    model=str(getattr(cfg, "model", "llama3.2:3b")),
                    timeout_seconds=float(getattr(cfg, "timeout_seconds", 10.0)),
                )
            )
            resp = self._ollama_answer(llm, question)
            if resp:
                beep_success()
                speech.say(resp)
                return True

        speech.say("I couldn't find an answer right now.")
        return True

    def _normalize_question(self, text: str) -> str:
        t = text.strip()
        t = re.sub(r"^jarvis\s+", "", t, flags=re.I)
        return t.strip()

    def _duckduckgo_instant_answer(self, q: str) -> str | None:
        try:
            r = requests.get(
                "https://api.duckduckgo.com/",
                params={"q": q, "format": "json", "no_html": 1, "no_redirect": 1},
                timeout=6,
            )
            r.raise_for_status()
            data: dict[str, Any] = r.json()
        except Exception as e:
            self.log.debug("ddg_error", error=str(e))
            return None

        abstract = str(data.get("AbstractText") or "").strip()
        heading = str(data.get("Heading") or "").strip()
        answer = str(data.get("Answer") or "").strip()

        if answer:
            return self._trim(answer)
        if abstract:
            prefix = f"{heading}. " if heading else ""
            return self._trim(prefix + abstract)

        # Sometimes "RelatedTopics" has useful snippets
        related = data.get("RelatedTopics")
        if isinstance(related, list):
            for item in related[:5]:
                if isinstance(item, dict) and item.get("Text"):
                    return self._trim(str(item.get("Text")))

        return None

    def _ollama_answer(self, llm: LLMClient, q: str) -> str | None:
        # Minimal direct call without changing router behavior.
        try:
            r = requests.post(
                f"{llm.cfg.base_url}/api/generate",
                json={
                    "model": llm.cfg.model,
                    "prompt": (
                        "Answer the question concisely and clearly. "
                        "If you are unsure, say so.\n\n"
                        f"Question: {q}\n"
                    ),
                    "stream": False,
                    "options": {"temperature": 0.2},
                },
                timeout=max(10.0, float(llm.cfg.timeout_seconds)),
            )
            r.raise_for_status()
            data: dict[str, Any] = r.json()
            out = str(data.get("response") or "").strip()
            return self._trim(out) if out else None
        except Exception as e:
            self.log.debug("ollama_answer_error", error=str(e))
            return None

    def _trim(self, s: str) -> str:
        s = re.sub(r"\s+", " ", s).strip()
        # Keep TTS from rambling.
        if len(s) > 400:
            return s[:400].rstrip() + "..."
        return s
