from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np


def _cosine_similarity(a: np.ndarray, b: np.ndarray) -> float:
    a = a.astype(np.float32, copy=False)
    b = b.astype(np.float32, copy=False)
    na = float(np.linalg.norm(a) + 1e-9)
    nb = float(np.linalg.norm(b) + 1e-9)
    return float(np.dot(a, b) / (na * nb))


def _spectral_voiceprint(audio: np.ndarray, sample_rate: int) -> np.ndarray:
    """Very lightweight "voiceprint": mean log power spectrum over frames.

    This is approximate (not secure against spoofing), but works as a simple
    per-user gate in a quiet environment.
    """

    if audio.ndim != 1:
        audio = audio.reshape(-1)

    # Normalize
    audio = audio.astype(np.float32, copy=False)
    audio = audio - float(np.mean(audio))
    peak = float(np.max(np.abs(audio)) + 1e-9)
    audio = audio / peak

    frame_len = int(0.025 * sample_rate)
    hop = int(0.010 * sample_rate)
    nfft = 512

    if len(audio) < frame_len:
        audio = np.pad(audio, (0, frame_len - len(audio)))

    frames = []
    for start in range(0, len(audio) - frame_len + 1, hop):
        frame = audio[start : start + frame_len]
        frame = frame * np.hanning(frame_len)
        spec = np.fft.rfft(frame, n=nfft)
        power = (np.abs(spec) ** 2).astype(np.float32)
        frames.append(power)

    if not frames:
        return np.zeros((nfft // 2 + 1,), dtype=np.float32)

    mean_power = np.mean(np.stack(frames, axis=0), axis=0)
    log_power = np.log(mean_power + 1e-7)

    # Keep a compact slice: skip DC and very high bins
    v = log_power[1:257]
    v = (v - float(np.mean(v))) / float(np.std(v) + 1e-6)
    return v.astype(np.float32)


@dataclass
class VoiceLock:
    voiceprint_path: Path
    similarity_threshold: float

    def is_enrolled(self) -> bool:
        return self.voiceprint_path.exists()

    def enroll(self, samples: list[np.ndarray], sample_rate: int) -> None:
        fps = [_spectral_voiceprint(s, sample_rate) for s in samples]
        avg = np.mean(np.stack(fps, axis=0), axis=0)
        self.voiceprint_path.parent.mkdir(parents=True, exist_ok=True)
        self.voiceprint_path.write_text(
            json.dumps({"version": 1, "vector": avg.tolist()}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def verify(self, sample: np.ndarray, sample_rate: int) -> tuple[bool, float]:
        if not self.is_enrolled():
            return True, 1.0

        data = json.loads(self.voiceprint_path.read_text(encoding="utf-8"))
        ref = np.array(data.get("vector", []), dtype=np.float32)
        if ref.size == 0:
            return True, 1.0

        cur = _spectral_voiceprint(sample, sample_rate)
        sim = _cosine_similarity(ref, cur)
        return sim >= self.similarity_threshold, sim
