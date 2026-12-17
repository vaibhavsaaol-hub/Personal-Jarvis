from __future__ import annotations

import json
import logging
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from jarvis.core.config import JarvisConfig


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class JarvisLogger:
    log_dir: Path
    unhandled_path: Path
    events_path: Path
    text_path: Path
    logger: logging.Logger

    @classmethod
    def from_config(cls, config: JarvisConfig) -> "JarvisLogger":
        log_dir = Path(config.logging.dir)
        log_dir.mkdir(parents=True, exist_ok=True)

        text_path = log_dir / getattr(config.logging, "text_file", "jarvis.log")
        console_level = getattr(config.logging, "console_level", "INFO")
        file_level = getattr(config.logging, "file_level", "DEBUG")

        logger = _build_py_logger(
            name="jarvis",
            console_level=console_level,
            file_level=file_level,
            text_path=text_path,
        )
        return cls(
            log_dir=log_dir,
            unhandled_path=log_dir / config.logging.unhandled_file,
            events_path=log_dir / config.logging.events_file,
            text_path=text_path,
            logger=logger,
        )

    def debug(self, msg: str, **data: Any) -> None:
        self.logger.debug(_fmt_msg(msg, data))

    def info(self, msg: str, **data: Any) -> None:
        self.logger.info(_fmt_msg(msg, data))

    def warning(self, msg: str, **data: Any) -> None:
        self.logger.warning(_fmt_msg(msg, data))

    def error(self, msg: str, **data: Any) -> None:
        self.logger.error(_fmt_msg(msg, data))

    def exception(self, msg: str, **data: Any) -> None:
        self.logger.exception(_fmt_msg(msg, data))

    def event(self, name: str, data: dict[str, Any] | None = None) -> None:
        payload = {"ts": _now_iso(), "event": name, "data": data or {}}
        self.events_path.parent.mkdir(parents=True, exist_ok=True)
        with self.events_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(payload, ensure_ascii=False) + "\n")

    def heard(self, text: str) -> None:
        # Console + structured event
        self.info(f"USER: {text}")
        self.event("heard", {"text": text})

    def said(self, text: str) -> None:
        # Console + structured event
        self.info(f"JARVIS: {text}")
        self.event("say", {"text": text})

    def unhandled(self, text: str) -> None:
        payload = {"ts": _now_iso(), "text": text}
        self.unhandled_path.parent.mkdir(parents=True, exist_ok=True)
        with self.unhandled_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(payload, ensure_ascii=False) + "\n")
        self.warning("Unhandled command", text=text)


def _parse_level(level: str, default: int) -> int:
    lvl = (level or "").strip().upper()
    return {
        "CRITICAL": logging.CRITICAL,
        "ERROR": logging.ERROR,
        "WARNING": logging.WARNING,
        "WARN": logging.WARNING,
        "INFO": logging.INFO,
        "DEBUG": logging.DEBUG,
    }.get(lvl, default)


def _build_py_logger(name: str, console_level: str, file_level: str, text_path: Path) -> logging.Logger:
    logger = logging.getLogger(name)
    logger.setLevel(logging.DEBUG)
    logger.propagate = False

    # Avoid duplicate handlers if JarvisLogger is created multiple times.
    if getattr(logger, "_jarvis_configured", False):
        return logger

    fmt = logging.Formatter("%(asctime)s | %(levelname)s | %(message)s")

    ch = logging.StreamHandler(sys.stdout)
    ch.setLevel(_parse_level(console_level, logging.INFO))
    ch.setFormatter(fmt)
    logger.addHandler(ch)

    fh = logging.FileHandler(str(text_path), encoding="utf-8")
    fh.setLevel(_parse_level(file_level, logging.DEBUG))
    fh.setFormatter(fmt)
    logger.addHandler(fh)

    setattr(logger, "_jarvis_configured", True)
    return logger


def _fmt_msg(msg: str, data: dict[str, Any]) -> str:
    if not data:
        return msg
    # Keep console readable but still structured.
    parts = [msg]
    for k, v in data.items():
        parts.append(f"{k}={v!r}")
    return " | ".join(parts)
