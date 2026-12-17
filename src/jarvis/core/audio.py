from __future__ import annotations

import sys


def beep() -> None:
    """Short audible cue (Windows)"""
    if sys.platform.startswith("win"):
        import winsound

        winsound.MessageBeep(winsound.MB_OK)


def beep_active() -> None:
    """Cue that Jarvis is running/armed (Windows)."""
    if sys.platform.startswith("win"):
        import winsound

        try:
            winsound.Beep(880, 120)
        except Exception:
            winsound.MessageBeep(winsound.MB_ICONASTERISK)


def beep_wake() -> None:
    """Cue that wake phrase was detected (Windows)."""
    if sys.platform.startswith("win"):
        import winsound

        try:
            winsound.Beep(1175, 90)
        except Exception:
            winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)


def beep_success() -> None:
    """Cue that a command/task completed successfully (Windows)."""
    if sys.platform.startswith("win"):
        import winsound

        try:
            winsound.Beep(988, 90)
            winsound.Beep(1318, 90)
        except Exception:
            winsound.MessageBeep(winsound.MB_ICONASTERISK)
