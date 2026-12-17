from __future__ import annotations

from dataclasses import dataclass

from jarvis.core.config import JarvisConfig
from jarvis.core.logging import JarvisLogger
from jarvis.core.speech import SpeechIO
from jarvis.core.agent import Agent
from jarvis.core.llm import LLMClient, LLMConfig
from jarvis.agents.clipboard_typing import ClipboardTypingAgent
from jarvis.agents.in_app_search import InAppSearchAgent
from jarvis.agents.media_control import MediaControlAgent
from jarvis.agents.screenshot import ScreenshotAgent
from jarvis.agents.window_control import WindowControlAgent
from jarvis.agents.apps import AppsAgent
from jarvis.agents.file_search import FileSearchAgent
from jarvis.agents.web_search import WebSearchAgent
from jarvis.agents.websites import WebsitesAgent
from jarvis.agents.movies import MoviesAgent
from jarvis.agents.games import GamesAgent
from jarvis.agents.file_ops import FileOpsAgent
from jarvis.agents.system_control import SystemControlAgent
from jarvis.agents.vscode_control import VSCodeControlAgent
from jarvis.agents.refresh_apps import RefreshAppsAgent
from jarvis.agents.chat import ChatAgent


@dataclass
class AgentRouter:
    config: JarvisConfig
    log: JarvisLogger
    agents: list[Agent]
    llm: LLMClient | None = None

    @classmethod
    def default(cls, config: JarvisConfig, log: JarvisLogger) -> "AgentRouter":
        agents: list[Agent] = [
            RefreshAppsAgent(config, log),
            SystemControlAgent(config, log),
            MediaControlAgent(config, log),
            WindowControlAgent(config, log),
            InAppSearchAgent(config, log),
            VSCodeControlAgent(config, log),
            ClipboardTypingAgent(config, log),
            ScreenshotAgent(config, log),
            FileOpsAgent(config, log),
            FileSearchAgent(config, log),
            MoviesAgent(config, log),
            GamesAgent(config, log),
            WebsitesAgent(config, log),
            WebSearchAgent(config, log),
            AppsAgent(config, log),
            ChatAgent(config, log),
        ]
        llm_cfg = LLMConfig(
            enabled=bool(config.llm_router.enabled),
            engine=str(config.llm_router.engine),
            base_url=str(config.llm_router.base_url),
            model=str(config.llm_router.model),
            timeout_seconds=float(config.llm_router.timeout_seconds),
        )
        llm = LLMClient(llm_cfg) if llm_cfg.enabled else None
        return cls(config=config, log=log, agents=agents, llm=llm)

    def route(self, text: str, speech: SpeechIO) -> bool:
        # 1) Optional AI router (local via Ollama). If it fails, fall back.
        if self.llm is not None:
            agent_specs = [
                {
                    "name": a.name,
                    "description": a.__class__.__doc__ or a.name,
                }
                for a in self.agents
            ]
            decision = self.llm.choose_agent(text, agent_specs)

            # Always log the LLM decision (or failure) to make routing debuggable.
            self.log.event(
                "route_llm_decision",
                {
                    "text": text,
                    "agent": decision.agent,
                    "reason": decision.reason,
                    "error": decision.error,
                    "raw": (decision.raw_response or "")[:800],
                },
            )
            self.log.debug(
                "route_llm_decision",
                agent=decision.agent,
                reason=(decision.reason or "")[:200],
                error=decision.error,
                text=text,
            )

            if decision.agent:
                for a in self.agents:
                    if a.name == decision.agent:
                        self.log.event("route_llm", {"agent": decision.agent, "text": text})
                        self.log.debug("route_llm", agent=decision.agent, text=text)
                        try:
                            ok = a.handle(text, speech)
                            if ok:
                                return True
                            self.log.event(
                                "route_llm_declined",
                                {"agent": decision.agent, "text": text},
                            )
                            self.log.debug(
                                "route_llm_declined",
                                agent=decision.agent,
                                text=text,
                            )
                        except Exception as e:
                            self.log.exception("agent_error", agent=decision.agent, error=str(e))
                            self.log.event(
                                "agent_error",
                                {"agent": decision.agent, "text": text, "error": str(e)},
                            )

        scored: list[tuple[float, Agent]] = []
        for agent in self.agents:
            score = agent.can_handle(text)
            if score > 0:
                scored.append((score, agent))

        if not scored:
            return False

        scored.sort(key=lambda x: x[0], reverse=True)
        # Log candidates for visibility (cap size to keep logs readable).
        candidates: list[dict[str, str | float]] = [
            {"agent": a.name, "score": float(s)} for (s, a) in scored[:15]
        ]
        self.log.event("route_candidates", {"text": text, "candidates": candidates})
        self.log.debug("route_candidates", text=text, candidates=candidates)

        # Try candidates in score order until one handles it.
        for score, agent in scored:
            self.log.event("route_try", {"agent": agent.name, "text": text, "score": score})
            self.log.debug("route_try", agent=agent.name, score=score, text=text)
            try:
                ok = agent.handle(text, speech)
                if ok:
                    self.log.event("route", {"agent": agent.name, "text": text, "score": score})
                    self.log.debug("route", agent=agent.name, score=score, text=text)
                    return True
            except Exception as e:
                self.log.exception("agent_error", agent=agent.name, error=str(e))
                self.log.event("agent_error", {"agent": agent.name, "text": text, "error": str(e)})
                try:
                    speech.say("That failed. Check the console logs.")
                except Exception:
                    pass
                return True

        return False
