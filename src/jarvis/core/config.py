from __future__ import annotations

import json
import os
from pathlib import Path
from typing import cast

from pydantic import BaseModel, Field


class STTConfig(BaseModel):
    engine: str = "vosk"
    vosk_model_path: Path = Path("models/vosk-model-small-en-us-0.15")
    sample_rate: int = 16000
    # Optional sounddevice input device (index or name substring).
    input_device: int | str | None = None
    # Google Speech Recognition settings (online). Used when stt.engine == "google".
    google_language: str = "en-US"

    # Optional split: keep wake phrase offline (vosk) but use a different engine for commands.
    # If not set, commands use `stt.engine`.
    command_engine: str | None = None
    # If command_engine fails/returns empty, optionally fall back to this engine (typically "vosk").
    command_fallback_engine: str | None = "vosk"


class TTSConfig(BaseModel):
    engine: str = "pyttsx3"
    rate: int = 185
    voice_contains: str = ""


class PathsConfig(BaseModel):
    movies_dirs: list[str] = Field(default_factory=list)
    downloads_dir: str = ""


class SafetyConfig(BaseModel):
    require_confirmation_for_delete: bool = True
    confirm_phrase: str = "yes delete"


class LoggingConfig(BaseModel):
    dir: str = "logs"
    unhandled_file: str = "unhandled_commands.jsonl"
    events_file: str = "events.jsonl"
    text_file: str = "jarvis.log"
    console_level: str = "INFO"
    file_level: str = "DEBUG"


class VoiceLockConfig(BaseModel):
    enabled: bool = False
    voiceprint_path: str = "voiceprints/enrolled.json"
    sample_seconds: float = 2.0
    similarity_threshold: float = 0.86


class LLMRouterConfig(BaseModel):
    enabled: bool = False
    engine: str = "ollama"
    base_url: str = "http://127.0.0.1:11434"
    model: str = "llama3.2:3b"
    timeout_seconds: float = 6.0


class JarvisConfig(BaseModel):
    assistant_name: str = "Jarvis"
    activation_phrase: str = "hello jarvis"
    listen_timeout_seconds: int = 8

    stt: STTConfig = Field(default_factory=STTConfig)
    tts: TTSConfig = Field(default_factory=TTSConfig)
    paths: PathsConfig = Field(default_factory=PathsConfig)
    safety: SafetyConfig = Field(default_factory=SafetyConfig)
    voice_lock: VoiceLockConfig = Field(default_factory=VoiceLockConfig)
    llm_router: LLMRouterConfig = Field(default_factory=LLMRouterConfig)
    logging: LoggingConfig = Field(default_factory=LoggingConfig)

    # Simple extension points used by agents
    # `apps` can be either:
    # - {"brave": "C:/.../brave.exe"}
    # - {"brave": {"cmd": "C:/.../brave.exe", "aliases": ["browser", "brave browser"]}}
    apps: dict[str, object] = Field(default_factory=dict)
    # Optional generated app index (produced by `refresh-apps`).
    apps_index_path: str = "apps_index.json"
    apps_scan_dirs: list[str] = Field(default_factory=list)
    sites: dict[str, object] = Field(default_factory=dict)
    notes_dir: str = "notes"
    search_roots: list[str] = Field(default_factory=list)
    screenshots_dir: str = ""

    # Games
    games: dict[str, object] = Field(default_factory=dict)
    games_dirs: list[str] = Field(default_factory=list)


def load_config(path: Path) -> JarvisConfig:
    raw = cast(dict[str, object], json.loads(path.read_text(encoding="utf-8"))) if path.exists() else {}
    config = JarvisConfig.model_validate(raw)

    # Optional env overrides
    vosk_model_path = os.getenv("VOSK_MODEL_PATH")
    if vosk_model_path:
        config.stt.vosk_model_path = Path(vosk_model_path)

    activation_phrase = os.getenv("ACTIVATION_PHRASE")
    if activation_phrase:
        config.activation_phrase = activation_phrase

    return config
