from __future__ import annotations

import re
import subprocess

from jarvis.core.agent import Agent
from jarvis.core.speech import SpeechIO


class SystemControlAgent(Agent):
    name = "system"

    def can_handle(self, text: str) -> float:
        t = text.lower()
        if any(k in t for k in ["lock", "shutdown", "restart", "sleep"]):
            return 0.85
        return 0.0

    def handle(self, text: str, speech: SpeechIO) -> bool:
        t = text.lower().strip()

        if "lock" in t:
            # Locking is non-destructive
            try:
                subprocess.Popen(["rundll32.exe", "user32.dll,LockWorkStation"], shell=False)
                speech.say("Locked.")
                return True
            except Exception:
                return False

        if "sleep" in t:
            # Requires confirmation
            if not speech.confirm("I will put the computer to sleep.", self.config.safety.confirm_phrase):
                speech.say("Cancelled.")
                return True
            subprocess.Popen(["rundll32.exe", "powrprof.dll,SetSuspendState", "0,1,0"], shell=False)
            return True

        if "restart" in t:
            if not speech.confirm("I will restart this computer.", self.config.safety.confirm_phrase):
                speech.say("Cancelled.")
                return True
            subprocess.Popen(["shutdown", "/r", "/t", "0"], shell=False)
            return True

        if "shutdown" in t:
            if not speech.confirm("I will shut down this computer.", self.config.safety.confirm_phrase):
                speech.say("Cancelled.")
                return True
            subprocess.Popen(["shutdown", "/s", "/t", "0"], shell=False)
            return True

        # Basic "cancel shutdown"
        if re.search(r"\bcancel\b", t) and "shutdown" in t:
            subprocess.Popen(["shutdown", "/a"], shell=False)
            speech.say("Cancelled shutdown.")
            return True

        return False
