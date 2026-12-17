from __future__ import annotations

import re
import time
import ctypes

from jarvis.core.agent import Agent
from jarvis.core.speech import SpeechIO


# Virtual-key codes
VK_VOLUME_MUTE = 0xAD
VK_VOLUME_DOWN = 0xAE
VK_VOLUME_UP = 0xAF
VK_MEDIA_NEXT_TRACK = 0xB0
VK_MEDIA_PREV_TRACK = 0xB1
VK_MEDIA_STOP = 0xB2
VK_MEDIA_PLAY_PAUSE = 0xB3

KEYEVENTF_KEYUP = 0x0002


def _press_vk(vk: int) -> None:
    user32 = ctypes.windll.user32
    user32.keybd_event(vk, 0, 0, 0)
    time.sleep(0.02)
    user32.keybd_event(vk, 0, KEYEVENTF_KEYUP, 0)


class MediaControlAgent(Agent):
    """Controls media keys and volume."""

    name = "media"

    def can_handle(self, text: str) -> float:
        t = text.lower()
        if any(k in t for k in ["volume", "mute", "unmute", "play", "pause", "next track", "previous track", "next song", "prev song", "stop music"]):
            return 0.85
        return 0.0

    def handle(self, text: str, speech: SpeechIO) -> bool:
        t = text.lower().strip()

        if "mute" in t and "unmute" not in t:
            _press_vk(VK_VOLUME_MUTE)
            speech.say("Muted.")
            return True

        if "unmute" in t:
            _press_vk(VK_VOLUME_MUTE)
            speech.say("Unmuted.")
            return True

        if "play" in t or "pause" in t or "play pause" in t:
            _press_vk(VK_MEDIA_PLAY_PAUSE)
            speech.say("Toggled play pause.")
            return True

        if "stop" in t and "music" in t:
            _press_vk(VK_MEDIA_STOP)
            speech.say("Stopped.")
            return True

        if "next" in t and ("track" in t or "song" in t):
            _press_vk(VK_MEDIA_NEXT_TRACK)
            speech.say("Next.")
            return True

        if ("previous" in t or "prev" in t) and ("track" in t or "song" in t):
            _press_vk(VK_MEDIA_PREV_TRACK)
            speech.say("Previous.")
            return True

        if "volume" in t:
            delta = self._parse_volume_delta(t)
            if delta == 0:
                if "up" in t:
                    delta = 10
                elif "down" in t:
                    delta = -10

            if delta != 0:
                steps = min(50, max(1, abs(delta) // 2))
                vk = VK_VOLUME_UP if delta > 0 else VK_VOLUME_DOWN
                for _ in range(steps):
                    _press_vk(vk)
                speech.say("Done.")
                return True

        return False

    def _parse_volume_delta(self, t: str) -> int:
        # examples: "volume up by 10", "decrease volume 20"
        m1 = re.search(r"\bby\s+(\d{1,3})\b", t)
        if m1:
            n = int(m1.group(1))
            if "down" in t or "decrease" in t or "lower" in t:
                return -n
            return n

        m2 = re.search(r"\b(volume\s+)?(up|down)\s+(\d{1,3})\b", t)
        if m2:
            n = int(m2.group(3))
            if m2.group(2) == "down":
                return -n
            return n
        if "decrease" in t or "lower" in t:
            return -10
        if "increase" in t or "raise" in t:
            return 10
        return 0
