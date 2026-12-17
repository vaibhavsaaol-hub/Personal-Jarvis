from __future__ import annotations

from dataclasses import dataclass

import win32gui  # type: ignore
import win32process  # type: ignore

import psutil


@dataclass(frozen=True)
class ActiveWindowInfo:
    title: str
    pid: int
    process_name: str
    exe: str


def get_active_window() -> ActiveWindowInfo | None:
    hwnd = win32gui.GetForegroundWindow()
    if not hwnd:
        return None

    title = win32gui.GetWindowText(hwnd) or ""
    _, pid = win32process.GetWindowThreadProcessId(hwnd)
    if not pid:
        return None

    try:
        p = psutil.Process(pid)
        name = p.name() or ""
        exe = p.exe() or ""
    except Exception:
        name = ""
        exe = ""

    return ActiveWindowInfo(title=title, pid=int(pid), process_name=name, exe=exe)
