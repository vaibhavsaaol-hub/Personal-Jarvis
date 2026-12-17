from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable


@dataclass(frozen=True)
class DiscoveredApp:
    name: str
    cmd: str
    aliases: tuple[str, ...]


def default_scan_dirs() -> list[Path]:
    # Start Menu shortcuts are the most reliable "installed app" index.
    appdata = os.getenv("APPDATA") or ""
    programdata = os.getenv("ProgramData") or os.getenv("PROGRAMDATA") or ""
    userprofile = os.getenv("USERPROFILE") or ""

    dirs: list[Path] = []
    if appdata:
        dirs.append(Path(appdata) / "Microsoft/Windows/Start Menu/Programs")
    if programdata:
        dirs.append(Path(programdata) / "Microsoft/Windows/Start Menu/Programs")
    if userprofile:
        dirs.append(Path(userprofile) / "Desktop")
    # Public desktop sometimes contains app shortcuts
    dirs.append(Path("C:/Users/Public/Desktop"))

    # De-dup while preserving order
    seen: set[str] = set()
    out: list[Path] = []
    for d in dirs:
        key = str(d).lower()
        if key in seen:
            continue
        seen.add(key)
        out.append(d)
    return out


def discover_apps(scan_dirs: Iterable[Path]) -> list[DiscoveredApp]:
    candidates: list[tuple[str, str]] = []

    for root in scan_dirs:
        try:
            if not root.exists():
                continue
        except Exception:
            continue

        for ext in ("*.lnk", "*.url", "*.exe"):
            try:
                for p in root.rglob(ext):
                    if p.name.startswith("~"):
                        continue
                    name = _clean_name(p.stem if p.suffix.lower() != ".exe" else p.stem)
                    if not name:
                        continue
                    candidates.append((name, str(p)))
            except Exception:
                continue

    # Deduplicate by normalized name, prefer .lnk over others
    by_name: dict[str, tuple[str, str]] = {}
    for name, cmd in candidates:
        key = _norm(name)
        prev = by_name.get(key)
        if prev is None:
            by_name[key] = (name, cmd)
            continue
        # Prefer .lnk
        prev_cmd = prev[1].lower()
        if prev_cmd.endswith(".lnk"):
            continue
        if str(cmd).lower().endswith(".lnk"):
            by_name[key] = (name, cmd)

    apps: list[DiscoveredApp] = []
    for _, (name, cmd) in sorted(by_name.items(), key=lambda x: x[0]):
        aliases = tuple(_generate_aliases(name))
        apps.append(DiscoveredApp(name=name, cmd=cmd, aliases=aliases))
    return apps


def save_index(path: Path, apps: list[DiscoveredApp]) -> None:
    payload = {
        "version": 1,
        "apps": [
            {
                "name": a.name,
                "cmd": a.cmd,
                "aliases": list(a.aliases),
            }
            for a in apps
        ],
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def load_index(path: Path) -> dict[str, object]:
    """Return a config-style mapping: {name: {cmd: ..., aliases:[...]}}"""
    if not path.exists():
        return {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}

    apps = raw.get("apps") if isinstance(raw, dict) else None
    if not isinstance(apps, list):
        return {}

    out: dict[str, object] = {}
    for item in apps:
        if not isinstance(item, dict):
            continue
        name = str(item.get("name") or "").strip()
        cmd = str(item.get("cmd") or "").strip()
        if not name or not cmd:
            continue
        aliases = item.get("aliases") or []
        if isinstance(aliases, str):
            aliases = [aliases]
        out[name] = {"cmd": cmd, "aliases": [str(a) for a in aliases if str(a).strip()]}
    return out


_STOPWORDS = {
    "the",
    "a",
    "an",
    "app",
    "application",
    "launcher",
    "setup",
    "installer",
    "update",
    "uninstall",
    "help",
    "microsoft",
}


def _generate_aliases(name: str) -> list[str]:
    n = _norm(name)
    tokens = [t for t in n.split() if t and t not in _STOPWORDS]
    aliases: list[str] = []

    # Full normalized name
    if n:
        aliases.append(n)

    # Without stopwords
    if tokens:
        aliases.append(" ".join(tokens))

    # First token (avoid super short)
    if tokens and len(tokens[0]) >= 4:
        aliases.append(tokens[0])

    # Acronym
    if len(tokens) >= 2:
        ac = "".join(t[0] for t in tokens if t)
        if 2 <= len(ac) <= 6:
            aliases.append(ac)

    # Remove duplicates while keeping order
    seen: set[str] = set()
    out: list[str] = []
    for a in aliases:
        a = a.strip()
        if not a:
            continue
        if a in seen:
            continue
        seen.add(a)
        out.append(a)
    return out


def _clean_name(s: str) -> str:
    s = s.strip()
    s = re.sub(r"\s+", " ", s)
    # Remove common suffixes in shortcut names
    s = re.sub(r"\s+-\s+shortcut$", "", s, flags=re.I)
    s = re.sub(r"\s+\(\d+\)$", "", s)
    return s.strip()


def _norm(s: str) -> str:
    s = s.lower().strip()
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return " ".join(s.split())
