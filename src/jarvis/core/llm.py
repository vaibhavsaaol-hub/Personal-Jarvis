from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

import requests


@dataclass
class LLMConfig:
    enabled: bool = False
    engine: str = "ollama"
    base_url: str = "http://127.0.0.1:11434"
    model: str = "llama3.2:3b"
    timeout_seconds: float = 6.0


class LLMClient:
    def __init__(self, cfg: LLMConfig) -> None:
        self.cfg = cfg

    def choose_agent(self, text: str, agents: list[dict[str, str]]) -> "LLMRouteDecision":
        """Return an LLM routing decision.

        Uses Ollama (local) if enabled and reachable.
        """
        if not self.cfg.enabled or self.cfg.engine.lower() != "ollama":
            return LLMRouteDecision(agent=None, reason=None, raw_response=None, error="llm_disabled")

        prompt = self._build_prompt(text, agents)
        try:
            r = requests.post(
                f"{self.cfg.base_url}/api/generate",
                json={
                    "model": self.cfg.model,
                    "prompt": prompt,
                    "stream": False,
                    "options": {"temperature": 0.1},
                },
                timeout=self.cfg.timeout_seconds,
            )
            r.raise_for_status()
            data: dict[str, Any] = r.json()
            out = (data.get("response") or "").strip()
        except Exception as e:
            return LLMRouteDecision(agent=None, reason=None, raw_response=None, error=str(e))

        decision = self._parse_decision(out, agents)
        if decision.error is None:
            return decision
        # Keep raw output even on parse errors for debugging.
        return LLMRouteDecision(agent=None, reason=None, raw_response=out, error=decision.error)

    def _build_prompt(self, text: str, agents: list[dict[str, str]]) -> str:
        agent_lines = "\n".join([f"- {a['name']}: {a['description']}" for a in agents])
        allowed = ", ".join([a["name"] for a in agents])
        return (
            "You are a command router for a Windows voice assistant.\n"
            "Choose the single best agent to handle the user command.\n"
            "Return ONLY valid JSON in this exact shape: {\"agent\": \"<name>\", \"reason\": \"<short>\"} or {\"agent\": null, \"reason\": \"<short>\"}.\n"
            f"Allowed agent names: {allowed}.\n\n"
            f"Agents:\n{agent_lines}\n\n"
            f"Command: {text}\n"
        )

    def _parse_decision(self, out: str, agents: list[dict[str, str]]) -> "LLMRouteDecision":
        names = {a["name"] for a in agents}
        try:
            obj = json.loads(out)
        except Exception:
            return LLMRouteDecision(agent=None, reason=None, raw_response=out, error="invalid_json")

        agent = obj.get("agent")
        reason = obj.get("reason")
        if isinstance(reason, str):
            reason = reason.strip()
        else:
            reason = None

        if agent is None:
            return LLMRouteDecision(agent=None, reason=reason, raw_response=out, error=None)
        if isinstance(agent, str) and agent in names:
            return LLMRouteDecision(agent=agent, reason=reason, raw_response=out, error=None)
        return LLMRouteDecision(agent=None, reason=reason, raw_response=out, error="invalid_agent")


@dataclass
class LLMRouteDecision:
    agent: str | None
    reason: str | None
    raw_response: str | None
    error: str | None
