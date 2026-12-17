from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

from jarvis.core.audio import beep, beep_active, beep_wake
from jarvis.core.config import JarvisConfig, load_config
from jarvis.core.logging import JarvisLogger
from jarvis.core.router import AgentRouter
from jarvis.core.speech import SpeechIO, list_input_devices
from jarvis.core.startup import install_startup_shortcut
from jarvis.core.utils import is_running_as_admin
from jarvis.core.voice_lock import VoiceLock
from jarvis.core.app_index import default_scan_dirs, discover_apps, save_index


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="jarvis", description="Local multi-agent voice assistant")
    sub = parser.add_subparsers(dest="cmd")

    sub.add_parser("run", help="Run Jarvis (default)")

    p_install = sub.add_parser("install-startup", help="Install Jarvis to Windows startup")
    p_install.add_argument(
        "--name",
        default="Jarvis",
        help="Shortcut name shown in Startup folder",
    )

    p_enroll = sub.add_parser("enroll-voice", help="Enroll your voice for voice-lock")
    p_enroll.add_argument("--samples", type=int, default=3, help="Number of samples to record")
    p_enroll.add_argument("--seconds", type=float, default=None, help="Seconds per sample (defaults to config)")

    sub.add_parser("status", help="Print basic status and exit")
    sub.add_parser("devices", help="List available microphone input devices and exit")
    sub.add_parser("refresh-apps", help="Scan Start Menu/Desktop shortcuts and refresh discovered app list")
    return parser


def _print_status(config: JarvisConfig) -> int:
    status: dict[str, Any] = {
        "assistant_name": config.assistant_name,
        "activation_phrase": config.activation_phrase,
        "admin": is_running_as_admin(),
        "stt_engine": str(getattr(config.stt, "engine", "vosk")),
        "stt_command_engine": str(getattr(config.stt, "command_engine", None) or ""),
        "stt_command_fallback": str(getattr(config.stt, "command_fallback_engine", None) or ""),
        "vosk_model_path": str(config.stt.vosk_model_path),
        "voice_lock_enabled": bool(config.voice_lock.enabled),
        "voiceprint_path": config.voice_lock.voiceprint_path,
    }
    print(json.dumps(status, indent=2))
    return 0


def _print_devices() -> int:
    devices = list_input_devices()
    if not devices:
        print("No input devices found.")
        return 1
    print(json.dumps(devices, indent=2))
    return 0


def main(argv: list[str]) -> int:
    load_dotenv(override=True)

    parser = build_parser()
    args = parser.parse_args(argv)

    config = load_config(Path("config.json"))

    if args.cmd == "status":
        return _print_status(config)

    if args.cmd == "devices":
        return _print_devices()

    if args.cmd == "refresh-apps":
        # Build logger for consistent output.
        log = JarvisLogger.from_config(config)
        index_path = Path(getattr(config, "apps_index_path", "apps_index.json"))
        scan_dirs = []
        if getattr(config, "apps_scan_dirs", None):
            scan_dirs = [Path(str(p)) for p in config.apps_scan_dirs]
        else:
            scan_dirs = default_scan_dirs()
        apps = discover_apps(scan_dirs)
        save_index(index_path, apps)
        log.info("apps_index_refreshed", count=len(apps), path=str(index_path))
        print(f"Refreshed app index: {len(apps)} apps -> {index_path}")
        return 0

    if args.cmd == "install-startup":
        install_startup_shortcut(app_name=args.name)
        print("Installed startup shortcut.")
        return 0

    # Build logger early so enroll can log, too
    log = JarvisLogger.from_config(config)

    if args.cmd == "enroll-voice":
        try:
            speech = SpeechIO.from_config(config, log)
        except Exception as e:
            print(f"Jarvis failed to initialize speech: {e}")
            print("See README.md for Vosk model setup.")
            return 2

        seconds = float(args.seconds) if args.seconds is not None else float(config.voice_lock.sample_seconds)
        vl = VoiceLock(Path(config.voice_lock.voiceprint_path), float(config.voice_lock.similarity_threshold))
        speech.say("Starting voice enrollment.")

        samples = []
        for i in range(int(args.samples)):
            speech.say(f"Sample {i+1}. Speak normally.")
            beep()
            samples.append(speech.record_seconds(seconds))

        vl.enroll(samples, config.stt.sample_rate)
        log.event("voice_enroll", {"samples": int(args.samples), "seconds": seconds})
        speech.say("Voice enrolled.")
        print(f"Enrolled voice saved to {vl.voiceprint_path}")
        return 0

    # Default: run
    try:
        speech = SpeechIO.from_config(config, log)
    except Exception as e:
        log.exception("speech_init_failed", error=str(e))
        print(f"Jarvis failed to initialize speech: {e}")
        print("See README.md for Vosk model setup.")
        return 2
    router = AgentRouter.default(config, log)

    voice_lock = VoiceLock(Path(config.voice_lock.voiceprint_path), float(config.voice_lock.similarity_threshold))

    log.event("app_start", {"admin": is_running_as_admin()})

    speech.say(f"{config.assistant_name} online.")
    beep_active()
    speech.say(f"Say {config.activation_phrase} when you're ready.")

    try:
        while True:
            # Activation
            log.info("ACTIVE: waiting for wake phrase", phrase=config.activation_phrase)
            speech.await_activation_phrase(config.activation_phrase)
            log.info("Activation phrase detected")
            beep_wake()

            # Optional voice lock gate
            if config.voice_lock.enabled and voice_lock.is_enrolled():
                try:
                    sample = speech.record_seconds(float(config.voice_lock.sample_seconds))
                    ok, sim = voice_lock.verify(sample, config.stt.sample_rate)
                    log.debug("voice_check", ok=ok, similarity=sim)
                    log.event("voice_check", {"ok": ok, "similarity": sim})
                    if not ok:
                        # Previously this failed silently, which looked like "not listening".
                        try:
                            speech.say("Voice not recognized.")
                        except Exception:
                            pass
                        continue
                except Exception as e:
                    log.exception("voice_check_error", error=str(e))
                    log.event("voice_check_error", {"error": str(e)})

            beep()
            speech.say("Listening.")

            text = speech.listen_once(timeout_seconds=config.listen_timeout_seconds)
            if not text:
                speech.say("I didn't catch that.")
                continue

            log.heard(text)

            # Built-in control: stop Jarvis
            lowered = text.strip().lower()
            if any(k in lowered for k in ["quit", "exit", "stop jarvis", "shutdown"]):
                log.event("app_stop", {"reason": lowered})
                speech.say("Goodbye.")
                break

            handled = router.route(text, speech)
            if not handled:
                log.unhandled(text)
                speech.say("I don't know how to do that yet. Logged it.")
            else:
                # Task acknowledgement cue
                try:
                    from jarvis.core.audio import beep_success

                    beep_success()
                except Exception:
                    pass
    except KeyboardInterrupt:
        log.info("Shutting down (KeyboardInterrupt).")
    except Exception as e:
        log.exception("fatal_error", error=str(e))
        try:
            speech.say("I hit an error. Check the console logs.")
        except Exception:
            pass
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
