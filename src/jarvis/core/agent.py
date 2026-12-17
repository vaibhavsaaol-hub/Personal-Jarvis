from __future__ import annotations

from abc import ABC, abstractmethod

from jarvis.core.config import JarvisConfig
from jarvis.core.logging import JarvisLogger
from jarvis.core.speech import SpeechIO


class Agent(ABC):
    name: str

    def __init__(self, config: JarvisConfig, log: JarvisLogger) -> None:
        self.config = config
        self.log = log

    @abstractmethod
    def can_handle(self, text: str) -> float:
        raise NotImplementedError

    @abstractmethod
    def handle(self, text: str, speech: SpeechIO) -> bool:
        raise NotImplementedError
