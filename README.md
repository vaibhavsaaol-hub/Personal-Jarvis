# Jarvis (local multi-agent voice assistant)

Jarvis is a **local-first** Windows voice assistant with a modular **agent** architecture.

## What it does (MVP)
- Listens for an activation phrase (default: `hello jarvis`).
- Transcribes your command (offline STT via Vosk).
- Routes the command to the best agent.
- Speaks responses (offline TTS via pyttsx3) and plays a short beep cue when it starts listening.
- Logs unknown/unhandled commands to `logs/unhandled_commands.jsonl` so you can build new agents.

## Included agents (starter pack)
- Apps: "open chrome", "open vscode" (configurable via `apps` in `config.json`)
- Websites: "open youtube", "visit gmail"
- Web search: "search how to bake bread"
- Movies: "I am bored, show me a movie" (random pick from your movie folders)
- File search: "find file resume" (searches configured roots)
- Media: "play", "pause", "next song", "volume up by 10", "mute"
- Window: "minimize", "maximize", "restore", "close window" (close requires confirmation)
- Typing/clipboard: "type hello", "copy this text", "paste clipboard" (typing/paste require confirmation)
- Screenshot: "take a screenshot" (saves and opens it)
- In-app control: if your active tab/app supports it
	- "search for lo-fi beats on youtube" (uses browser address bar)
	- "find on this page subscribe" / "search here for comments" (Ctrl+F)
- System: "lock", "restart", "shutdown" (restart/shutdown require confirmation)
- File ops: delete with explicit confirmation phrase

## Safety principles
- Destructive actions (delete/move) require explicit confirmation.
- Jarvis will **not** delete anything unless you confirm.
- “Admin access” is supported by running Jarvis elevated; it will not silently self-elevate.

## Quick start (Windows)
1) Create & activate a venv:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

2) Install deps:

```powershell
pip install -r requirements.txt
```

3) Download a Vosk model and set path in `.env` or `config.json`.

- Download a model from https://alphacephei.com/vosk/models
- Unzip it (e.g. `models/vosk-model-small-en-us-0.15`)

4) Run:

```powershell
python -m jarvis run
```

To stop Jarvis, say: "quit" / "exit" / "stop jarvis".

## Troubleshooting: “Jarvis isn’t listening”

Most common causes:
- You didn’t say the wake phrase first (default is `hello jarvis`). Jarvis waits for the wake phrase before it records your command.
- Voice lock is enabled and rejecting the voice check (it will now say “Voice not recognized.” when that happens).
- Jarvis is listening to the wrong microphone device.

### Pick the right microphone

If Windows’ default input device isn’t the one you’re speaking into, set `stt.input_device` in `config.json`.

Tip: run `python -m jarvis devices` to see input device indexes.

Example (device index):

```json
"stt": {
	"engine": "vosk",
	"vosk_model_path": "models/vosk-model-small-en-us-0.15",
	"sample_rate": 16000,
	"input_device": 1
}
```

### Temporarily disable voice lock

To confirm the issue is voice lock, set:

```json
"voice_lock": {"enabled": false}
```

## Useful commands

Print configuration + environment info (no microphone/audio init):

```powershell
python -m jarvis status
```

List microphone input devices (useful for `stt.input_device`):

```powershell
python -m jarvis devices
```

Refresh the discovered Windows app list (Start Menu/Desktop shortcuts):

```powershell
python -m jarvis refresh-apps
```

Enroll voice lock samples:

```powershell
python -m jarvis enroll-voice
```

If PowerShell venv activation is blocked, you can always run via:

```powershell
.\.venv\Scripts\python.exe -m jarvis run
```

## Configure

Main config file: `config.json`

Key settings:
- `activation_phrase`: the phrase Jarvis waits for (ex: `hello jarvis`)
- `stt.vosk_model_path`: local path to your unzipped Vosk model folder
- `stt.engine`: speech-to-text engine for commands (`vosk` offline, or `google` online)
- `paths.movies_dirs`: folders the Movies agent can pick from
- `apps`, `sites`, `games`: launch/URL entries with optional `aliases`
- `apps_index_path`: where the generated discovered app index is saved (default: `apps_index.json`)
- `apps_scan_dirs`: optional override directories to scan for shortcuts
- `voice_lock`: enable/disable and tune similarity threshold
- `llm_router`: optional local routing via Ollama
- `logging`: where logs go + console/file log levels

### Apps/Sites/Games alias examples

```json
"apps": {
	"brave": {"cmd": "C:/Program Files/BraveSoftware/Brave-Browser/Application/brave.exe", "aliases": ["browser", "brave browser"]},
	"vscode": {"cmd": "code", "aliases": ["vs code", "visual studio code", "code", "editor"]}
}
```

```json
"games": {
	"arc raiders": {"cmd": "C:/Games/ArcRaiders/ArcRaiders.exe", "aliases": ["arc", "raiders", "arcraiders"]}
}
```

### Debug logging

Jarvis prints transcripts to the console:
- `USER: ...` (what Vosk heard)
- `JARVIS: ...` (what Jarvis said)

Logs are also written to:
- `logs/jarvis.log` (plain text, includes exceptions/stack traces)
- `logs/events.jsonl` (structured JSONL events)

Tune verbosity in `config.json`:

```json
"logging": {
	"console_level": "DEBUG",
	"file_level": "DEBUG"
}

### Google Speech Recognition (online)

If you prefer Google STT for better recognition, you have two options.

Option A (simple): use Google for commands (wake phrase is still Vosk):

```json
"stt": {
	"engine": "vosk",
	"command_engine": "google",
	"command_fallback_engine": "vosk",
	"google_language": "en-US",
	"sample_rate": 16000,
	"vosk_model_path": "models/vosk-model-small-en-us-0.15"
}
```

Notes:
- Requires internet access.
- Jarvis still uses Vosk for wake-phrase detection (so keep the Vosk model installed).
- If Google returns nothing, Jarvis will fall back to Vosk for a few seconds.
```

## Install at startup
```powershell
python -m jarvis install-startup
```

## Voice lock (approximate)
Jarvis can optionally gate commands to your voice using a lightweight “voiceprint” similarity check.

1) Enroll your voice:

```powershell
python -m jarvis enroll-voice
```

2) Ensure `voice_lock.enabled` is true in `config.json`.

Limitations: this is not a secure biometric system and can be spoofed; it’s intended as a casual “keep others out” gate.

## Using AI (free)
Jarvis can optionally use a **local** LLM to choose the best agent for fuzzy commands (e.g., "I want to chill" → movies, "open my mail" → websites).

Recommended free option: **Ollama** (runs models locally, no paid API key).

1) Install Ollama, pull a small model:

```powershell
ollama pull llama3.2:3b
```

2) Enable in `config.json`:

```json
"llm_router": { "enabled": true, "engine": "ollama", "base_url": "http://127.0.0.1:11434", "model": "llama3.2:3b" }
```

If Ollama isn’t running, Jarvis automatically falls back to rule-based routing.

## Notes
- Speaker verification ("my voice only") is implemented as an optional feature stub. You can enable it once you add a speaker embedding model and enroll your voice.
