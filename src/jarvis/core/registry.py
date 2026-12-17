from __future__ import annotations

import random
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class LaunchEntry:
    name: str
    cmd: str
    aliases: tuple[str, ...]


def normalize_entries(raw: dict[str, object] | None) -> list[LaunchEntry]:
    if not raw:
        return []

    entries: list[LaunchEntry] = []
    for name, val in raw.items():
        if isinstance(val, str):
            entries.append(LaunchEntry(name=str(name), cmd=val, aliases=tuple()))
            continue

        if isinstance(val, dict):
            cmd = val.get("cmd") or val.get("path") or val.get("command")
            if not isinstance(cmd, str) or not cmd.strip():
                continue
            aliases = val.get("aliases") or val.get("aka") or []
            if isinstance(aliases, str):
                aliases = [aliases]
            alias_list = [str(a) for a in aliases if str(a).strip()]
            entries.append(LaunchEntry(name=str(name), cmd=str(cmd), aliases=tuple(alias_list)))
            continue

    return entries


def pick_random(entries: list[LaunchEntry]) -> LaunchEntry | None:
    return random.choice(entries) if entries else None


def best_match(query: str, entries: list[LaunchEntry], extra_aliases: dict[str, str] | None = None) -> LaunchEntry | None:
    """Fuzzy match by token overlap + substring.

    extra_aliases: maps an alias token to an entry name (e.g., {"browser": "brave"}).
    """
    q = _norm(query)
    if not q:
        return None

    # If query is a single alias that maps to a specific entry name.
    if extra_aliases and q in extra_aliases:
        forced = extra_aliases[q]
        for e in entries:
            if _norm(e.name) == _norm(forced):
                return e

    best: tuple[float, LaunchEntry] | None = None
    for e in entries:
        score = _score(q, e)
        if score <= 0:
            continue
        if best is None or score > best[0]:
            best = (score, e)

    return best[1] if best else None


def _score(q: str, e: LaunchEntry) -> float:
    candidates = [e.name, *list(e.aliases)]
    scores = [_score_str(q, _norm(c)) for c in candidates if c]
    return max(scores) if scores else 0.0


def _score_str(q: str, c: str) -> float:
    if not q or not c:
        return 0.0
    if q == c:
        return 1.0
    if q in c or c in q:
        return 0.85

    qt = set(q.split())
    ct = set(c.split())
    if not qt or not ct:
        return 0.0
    overlap = len(qt & ct)
    if overlap == 0:
        return 0.0
    return 0.4 + 0.6 * (overlap / max(len(qt), len(ct)))


def _norm(s: str) -> str:
    s = s.lower().strip()
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return " ".join(s.split())


def looks_like_path(cmd: str) -> bool:
    try:
        p = Path(cmd)
        return p.exists()
    except Exception:
        return False
