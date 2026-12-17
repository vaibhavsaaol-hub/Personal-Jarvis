from __future__ import annotations

import os
import sys
from pathlib import Path


def _startup_folder() -> Path:
    return Path(os.getenv("APPDATA", "")) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup"


def install_startup_shortcut(app_name: str = "Jarvis") -> None:
    """Creates a .lnk in the user's Startup folder.

    Uses pywin32 to create a shortcut that runs `python -m jarvis` in this folder.
    """
    startup = _startup_folder()
    startup.mkdir(parents=True, exist_ok=True)

    try:
        import win32com.client  # type: ignore
    except Exception as e:
        raise RuntimeError("pywin32 is required on Windows for startup shortcut") from e

    shell = win32com.client.Dispatch("WScript.Shell")
    shortcut_path = startup / f"{app_name}.lnk"

    # Best-effort python path
    python_exe = sys.executable
    target = python_exe
    args = "-m jarvis"

    shortcut = shell.CreateShortCut(str(shortcut_path))
    shortcut.Targetpath = target
    shortcut.Arguments = args
    shortcut.WorkingDirectory = str(Path.cwd())
    shortcut.IconLocation = target
    shortcut.Save()
