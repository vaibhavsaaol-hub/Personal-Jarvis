from __future__ import annotations

import json
import queue
import time
from dataclasses import dataclass
from typing import Any, cast

import sounddevice as sd
import vosk
import pyttsx3
import numpy as np
try:
    import speech_recognition as sr  # type: ignore
except Exception:  # pragma: no cover
    sr = None  # type: ignore

from jarvis.core.config import JarvisConfig
from jarvis.core.logging import JarvisLogger


def _wake_match(phrase: str, text: str) -> bool:
    """True if `text` contains `phrase`, tolerating small mis-hearings.

    The small Vosk model often hears "jarvis" as "travis", "jervis", "service", etc.
    Each phrase word must appear in order as a close-enough word in the text.
    """
    import difflib

    phrase = phrase.strip().lower()
    text = text.strip().lower()
    if not phrase or not text:
        return False
    if phrase in text:
        return True

    want = phrase.split()
    words = text.split()
    for i in range(len(words) - len(want) + 1):
        window = words[i : i + len(want)]
        if all(difflib.SequenceMatcher(None, w, h).ratio() >= 0.6 for w, h in zip(want, window)):
            return True
    # The distinctive last word alone (e.g. just "jarvis") is enough.
    last = want[-1]
    return len(last) >= 5 and any(difflib.SequenceMatcher(None, last, w).ratio() >= 0.8 for w in words)


def list_input_devices() -> list[dict[str, Any]]:
    """Return available input-capable audio devices (sounddevice)."""
    out: list[dict[str, Any]] = []
    try:
        devices = sd.query_devices()
    except Exception:
        return out

    for idx, d in enumerate(devices):
        try:
            max_in = int(d.get("max_input_channels") or 0)
        except Exception:
            max_in = 0
        if max_in <= 0:
            continue
        out.append(
            {
                "index": idx,
                "name": str(d.get("name") or ""),
                "hostapi": d.get("hostapi"),
                "default_samplerate": d.get("default_samplerate"),
                "max_input_channels": max_in,
            }
        )
    return out


def resolve_input_device(device: int | str | None) -> int | None:
    """Resolve a device index or name-substring to an input device index."""
    if device is None:
        # Try default input device first
        try:
            default_in = sd.default.device[0]
            if isinstance(default_in, int) and default_in >= 0:
                return default_in
        except Exception:
            pass

        devices = list_input_devices()
        return int(devices[0]["index"]) if devices else None

    if isinstance(device, int):
        return device

    needle = str(device).strip().lower()
    if not needle:
        return None

    for d in list_input_devices():
        if needle in str(d.get("name") or "").lower():
            return int(d["index"])
    return None


def validate_input_device(index: int | None) -> None:
    if index is None:
        raise RuntimeError(
            "No input microphone device found. "
            "Set stt.input_device in config.json (or connect/enable a mic in Windows)."
        )
    d = sd.query_devices(index)
    if int(d.get("max_input_channels") or 0) <= 0:
        raise RuntimeError(f"Audio device {index} is not an input device: {d.get('name')}")


@dataclass
class SpeechIO:
    config: JarvisConfig
    log: JarvisLogger
    tts: Any
    model: vosk.Model

    @classmethod
    def from_config(cls, config: JarvisConfig, log: JarvisLogger) -> "SpeechIO":
        tts = pyttsx3.init()
        tts.setProperty("rate", config.tts.rate)

        if config.tts.voice_contains:
            needle = config.tts.voice_contains.lower()
            voices = cast(list[Any], tts.getProperty("voices"))
            for voice in voices:
                if needle in (voice.name or "").lower() or needle in (voice.id or "").lower():
                    tts.setProperty("voice", voice.id)
                    break

        model_path = config.stt.vosk_model_path
        if not model_path.exists():
            raise RuntimeError(
                "Vosk model not found. Download a model and set stt.vosk_model_path in config.json "
                "(or set VOSK_MODEL_PATH in .env)."
            )
        model = vosk.Model(str(model_path))

        # Resolve/validate microphone device early so we fail fast with a clear error.
        resolved = resolve_input_device(getattr(config.stt, "input_device", None))
        validate_input_device(resolved)
        config.stt.input_device = resolved
        try:
            d = sd.query_devices(resolved)
            log.info("Audio input device", index=resolved, name=str(d.get("name") or ""))
        except Exception:
            log.info("Audio input device", index=resolved)

        return cls(config=config, log=log, tts=tts, model=model)

    def say(self, text: str) -> None:
        # Also prints to console via logger for easier debugging.
        self.log.said(text)
        self.tts.say(text)
        self.tts.runAndWait()

    def await_activation_phrase(self, phrase: str) -> None:
        """Simple activation: continuously listens for the phrase in partial results.

        This is not a true hotword engine; it’s a phrase-based gate using the same STT.
        """
        phrase = phrase.strip().lower()
        self.log.event("await_activation", {"phrase": phrase})

        while True:
            try:
                heard = self._listen_stream_until_match(match=phrase, max_seconds=0)
                if heard:
                    return
            except Exception:
                # If audio stream fails (wrong device, device busy, permissions), keep trying.
                # The exception details are already logged in _listen_stream_until_match.
                time.sleep(0.5)

    def listen_once(self, timeout_seconds: int) -> str:
        """Listen for a single command and return final transcript (best-effort)."""
        # Commands can use a different engine than wake phrase.
        engine = str(getattr(self.config.stt, "command_engine", None) or getattr(self.config.stt, "engine", "vosk") or "vosk").strip().lower()
        fallback = str(getattr(self.config.stt, "command_fallback_engine", None) or "").strip().lower() or None

        start = time.time()

        if engine == "google":
            out = self._listen_once_google(timeout_seconds)
            if out:
                return out

            # If Google produced nothing (or errored), optionally fall back to Vosk.
            if fallback == "vosk":
                remaining = max(0.0, float(timeout_seconds) - (time.time() - start))
                # Ensure we still try for a minimum window.
                rem_int = int(max(2.0, min(6.0, remaining))) if timeout_seconds else 4
                try:
                    text = self._listen_stream_until_match(match=None, max_seconds=rem_int)
                    return text or ""
                except Exception:
                    return ""

            return ""

        # Default: Vosk streaming
        try:
            text = self._listen_stream_until_match(match=None, max_seconds=timeout_seconds)
            return text or ""
        except Exception:
            return ""

    def _listen_once_google(self, timeout_seconds: int) -> str:
        """Record a short chunk, then transcribe using Google Web Speech (online).

        Notes:
        - Uses the SpeechRecognition library's recognize_google().
        - Requires internet access.
        - Wake phrase detection still uses Vosk streaming.
        """

        if sr is None:
            self.log.error("google_stt_unavailable", hint="pip install SpeechRecognition")
            return ""

        try:
            pcm, sr_hz = self._record_until_silence(max_seconds=float(timeout_seconds))
            if not pcm:
                return ""
            audio = sr.AudioData(pcm, sr_hz, 2)
            recog = sr.Recognizer()
            lang = str(getattr(self.config.stt, "google_language", "en-US") or "en-US")
            text = recog.recognize_google(audio, language=lang)
            return (text or "").strip().lower()
        except sr.UnknownValueError:
            return ""
        except Exception as e:
            self.log.exception("google_stt_error", error=str(e))
            return ""

    def _record_until_silence(
        self,
        max_seconds: float,
        *,
        min_seconds: float = 0.35,
        silence_seconds: float = 0.75,
        start_threshold_rms: float = 250.0,
        stop_threshold_rms: float = 160.0,
        blocksize: int = 1024,
    ) -> tuple[bytes, int]:
        """Record int16 mono PCM until trailing silence is detected (simple VAD)."""

        q: queue.Queue[bytes] = queue.Queue()

        def callback(indata: Any, frames: int, time_info: Any, status: Any) -> None:
            if status:
                pass
            q.put(bytes(indata))

        device = getattr(self.config.stt, "input_device", None)
        sr_hz = int(self.config.stt.sample_rate)

        started = False
        total_samples = 0
        silence_samples = 0
        min_samples = int(sr_hz * min_seconds)
        silence_needed = int(sr_hz * silence_seconds)

        chunks: list[bytes] = []
        start = time.time()

        with sd.RawInputStream(
            samplerate=sr_hz,
            blocksize=blocksize,
            dtype="int16",
            channels=1,
            callback=callback,
            device=device,
            latency="low",
        ):
            while True:
                if (time.time() - start) >= max_seconds:
                    break

                try:
                    data = q.get(timeout=0.25)
                except queue.Empty:
                    continue

                if not data:
                    continue

                chunks.append(data)
                # RMS for this frame
                frame = np.frombuffer(data, dtype=np.int16)
                if frame.size == 0:
                    continue
                rms = float(np.sqrt(np.mean(frame.astype(np.float32) ** 2)))

                total_samples += frame.size

                if not started:
                    if rms >= start_threshold_rms:
                        started = True
                    else:
                        # Don't let initial silence accumulate forever
                        if total_samples > int(sr_hz * 0.5) and not started:
                            # keep a bit of pre-roll and continue
                            pass

                if started:
                    if rms <= stop_threshold_rms:
                        silence_samples += frame.size
                    else:
                        silence_samples = 0

                    if total_samples >= min_samples and silence_samples >= silence_needed:
                        break

        pcm = b"".join(chunks)
        return pcm, sr_hz

    def confirm(self, prompt: str, confirm_phrase: str) -> bool:
        self.say(prompt)
        self.say(f"Say '{confirm_phrase}' to confirm.")
        text = self.listen_once(timeout_seconds=6).strip().lower()
        return text == confirm_phrase.strip().lower()

    def record_seconds(self, seconds: float) -> "np.ndarray":
        """Record raw audio for a fixed duration and return float32 mono."""
        frames = int(self.config.stt.sample_rate * seconds)
        device = getattr(self.config.stt, "input_device", None)
        # Validate once more in case device was changed on disk while running.
        validate_input_device(device if isinstance(device, int) else resolve_input_device(device))
        audio = sd.rec(
            frames,
            samplerate=self.config.stt.sample_rate,
            channels=1,
            dtype="float32",
            device=device,
        )
        sd.wait()
        return audio.reshape(-1)

    def _listen_stream_until_match(self, match: str | None, max_seconds: int) -> str | None:
        q: queue.Queue[bytes] = queue.Queue()

        def callback(indata: Any, frames: int, time_info: Any, status: Any) -> None:
            if status:
                pass
            q.put(bytes(indata))

        rec = vosk.KaldiRecognizer(self.model, self.config.stt.sample_rate)

        start = time.time()
        final_text: str | None = None
        last_partial: str | None = None

        device = getattr(self.config.stt, "input_device", None)
        blocksize = int(getattr(self.config.stt, "blocksize", 2000) or 2000)

        try:
            with sd.RawInputStream(
                samplerate=self.config.stt.sample_rate,
                blocksize=blocksize,
                dtype="int16",
                channels=1,
                callback=callback,
                device=device,
                latency="low",
            ):
                while True:
                    if max_seconds and (time.time() - start) > max_seconds:
                        break

                    try:
                        data = q.get(timeout=0.25)
                    except queue.Empty:
                        continue

                    if rec.AcceptWaveform(data):
                        res = json.loads(rec.Result())
                        text = (res.get("text") or "").strip().lower()
                        if text:
                            final_text = text
                            if match is None:
                                break
                            self.log.info("HEARD (waiting for wake phrase)", text=text)
                            if _wake_match(match, text):
                                return text
                    else:
                        pres = json.loads(rec.PartialResult())
                        partial = (pres.get("partial") or "").strip().lower()
                        if partial:
                            last_partial = partial
                        if match and _wake_match(match, partial):
                            return partial
        except Exception as e:
            # Surface audio/microphone problems in console + logs
            self.log.exception("audio_stream_error", error=str(e), match=match, max_seconds=max_seconds, device=device)
            raise

        if match is None:
            # If Vosk never produced a final segment before timeout,
            # fall back to the latest partial so normal-speed speech is not lost.
            return final_text or last_partial
        return None
