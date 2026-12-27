from __future__ import annotations

import json
import math
import os
import struct
import subprocess
import sys
import urllib.error
import urllib.request
import wave
from pathlib import Path
from typing import Any


def estimate_duration_ms(text: str, speed: float = 1.0) -> int:
    words = max(1, len(text.split()))
    # تقریباً 2.4 الفاظ فی سیکنڈ کا اوسط ڈرامائی انداز
    base_ms = int((words / 2.4) * 1000)
    adjusted = int(base_ms / max(0.5, min(2.0, speed)))
    return max(900, adjusted)


def write_silence_wav(out_path: Path, duration_ms: int, sample_rate: int = 22050) -> int:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    n_frames = max(1, int(sample_rate * (duration_ms / 1000.0)))
    with wave.open(str(out_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(b"\x00\x00" * n_frames)
    return int((n_frames / sample_rate) * 1000)


def write_fallback_voice_wav(
    out_path: Path,
    duration_ms: int,
    sample_rate: int = 22050,
    tone_hz: float = 200.0,
) -> int:
    """Termux/آف لائن ٹیسٹنگ کے لیے ہلکی فیڈ-ان/فیڈ-آؤٹ آڈیو ٹون۔"""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    n_frames = max(1, int(sample_rate * (duration_ms / 1000.0)))
    fade = min(int(sample_rate * 0.04), n_frames // 4)
    amplitude = 2200  # ہلکی اور صاف آواز

    frames = bytearray()
    for i in range(n_frames):
        env = 1.0
        if fade > 0:
            if i < fade:
                env = i / fade
            elif i >= n_frames - fade:
                env = (n_frames - i) / fade
        sample = int(amplitude * env * math.sin(2.0 * math.pi * tone_hz * (i / sample_rate)))
        frames.extend(struct.pack("<h", sample))

    with wave.open(str(out_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(bytes(frames))
    return int((n_frames / sample_rate) * 1000)


def synthesize_line(
    text: str,
    speaker: str,
    out_path: Path,
    voice_cfg: dict[str, Any],
    sample_rate: int = 22050,
    timeout_s: int = 20,
) -> tuple[int, str]:
    """واپسی: (duration_ms, mode) جہاں mode 'remote_tts' یا 'offline_fallback' ہوگا۔"""
    tts_url = os.environ.get("ALINGO_TTS_URL", "").strip()
    tts_token = os.environ.get("ALINGO_TTS_TOKEN", "").strip()
    speed = float(voice_cfg.get("speed", 1.0))
    tone_hz = float(voice_cfg.get("fallback_tone_hz", 200.0))

    if tts_url:
        payload = json.dumps(
            {
                "text": text,
                "speaker": speaker,
                "voice_id": voice_cfg.get("voice_id", "ur_male_calm_01"),
                "speed": speed,
                "sample_rate": sample_rate,
            },
            ensure_ascii=False,
        ).encode("utf-8")
        headers = {"Content-Type": "application/json"}
        if tts_token:
            headers["Authorization"] = f"Bearer {tts_token}"

        req = urllib.request.Request(tts_url, data=payload, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=timeout_s) as resp:
                data = resp.read()
                out_path.parent.mkdir(parents=True, exist_ok=True)
                out_path.write_bytes(data)
                with wave.open(str(out_path), "rb") as wf:
                    dur_ms = int((wf.getnframes() / wf.getframerate()) * 1000)
                return dur_ms, "remote_tts"
        except (urllib.error.URLError, TimeoutError, wave.Error, OSError):
            pass

    voice = voice_cfg.get("edge_voice", "ur-PK-AsadNeural")
    rate = f"{round((speed - 1) * 100):+d}%"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    mp3 = out_path.with_suffix(".mp3")
    try:
        subprocess.run([sys.executable, "-m", "edge_tts", "--voice", voice, f"--rate={rate}",
                        "--text", text, "--write-media", str(mp3)],
                       check=True, capture_output=True, timeout=60)
        subprocess.run(["ffmpeg", "-y", "-i", str(mp3), "-ar", str(sample_rate), "-ac", "1",
                        "-c:a", "pcm_s16le", str(out_path)],
                       check=True, capture_output=True, timeout=60)
        with wave.open(str(out_path), "rb") as wf:
            return int(wf.getnframes() / wf.getframerate() * 1000), "edge_tts"
    except (subprocess.SubprocessError, OSError, wave.Error) as exc:
        print(f"آواز نہیں بنی، ٹون استعمال ہو رہی ہے: {exc}")

    est_ms = estimate_duration_ms(text, speed=speed)
    actual_ms = write_fallback_voice_wav(
        out_path=out_path,
        duration_ms=est_ms,
        sample_rate=sample_rate,
        tone_hz=tone_hz,
    )
    return actual_ms, "offline_fallback"
