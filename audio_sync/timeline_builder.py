from __future__ import annotations

import json
import wave
from pathlib import Path
from typing import Any

from audio_sync.tts_engine import synthesize_line, write_silence_wav


def concat_wavs(wav_paths: list[Path], out_wav: Path, sample_rate: int = 22050) -> int:
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    total_frames = 0
    with wave.open(str(out_wav), "wb") as out_wf:
        out_wf.setnchannels(1)
        out_wf.setsampwidth(2)
        out_wf.setframerate(sample_rate)
        for p in wav_paths:
            with wave.open(str(p), "rb") as in_wf:
                frames = in_wf.readframes(in_wf.getnframes())
                out_wf.writeframes(frames)
                total_frames += in_wf.getnframes()
    return int((total_frames / sample_rate) * 1000)


def build_scene_timeline(
    window: dict[str, Any],
    voice_map: dict[str, Any],
    output_root: Path = Path("output"),
    branch: str = "branch_grace",
) -> Path:
    scene_id = window.get("scene_id", "sc_001")
    sample_rate = int(voice_map.get("sample_rate", 22050))
    micro_pause_ms = int(voice_map.get("micro_pause_ms", 450))
    tail_pause_ms = int(voice_map.get("tail_pause_ms", 800))
    voices = voice_map.get("voices", {})

    scene_dir = output_root / scene_id
    seg_dir = scene_dir / "segments"
    seg_dir.mkdir(parents=True, exist_ok=True)

    dialogue = window.get("dialogue", [])
    wav_parts: list[Path] = []
    segments: list[dict[str, Any]] = []
    cursor_ms = 0

    for idx, entry in enumerate(dialogue):
        speaker = entry.get("speaker", "art_zain")
        line = entry.get("line", "").strip()
        if not line:
            continue

        kind = "line_audio" if idx == 0 else "response_audio"
        voice_cfg = voices.get(speaker, {"voice_id": "ur_male_calm_01", "speed": 1.0, "fallback_tone_hz": 200})

        clip_path = seg_dir / f"{idx:02d}_{kind}.wav"
        dur_ms, mode = synthesize_line(
            text=line,
            speaker=speaker,
            out_path=clip_path,
            voice_cfg=voice_cfg,
            sample_rate=sample_rate,
        )
        wav_parts.append(clip_path)
        segments.append(
            {
                "kind": kind,
                "speaker": speaker,
                "tts_mode": mode,
                "text": line,
                "start_ms": cursor_ms,
                "end_ms": cursor_ms + dur_ms,
                "duration_ms": dur_ms,
            }
        )
        cursor_ms += dur_ms

        if idx < len(dialogue) - 1:
            pause_path = seg_dir / f"{idx:02d}_micro_pause.wav"
            p_ms = write_silence_wav(pause_path, micro_pause_ms, sample_rate=sample_rate)
            wav_parts.append(pause_path)
            segments.append(
                {
                    "kind": "micro_pause",
                    "speaker": "silence",
                    "tts_mode": "silence",
                    "text": "",
                    "start_ms": cursor_ms,
                    "end_ms": cursor_ms + p_ms,
                    "duration_ms": p_ms,
                }
            )
            cursor_ms += p_ms

    tail_path = seg_dir / "99_tail_pause.wav"
    t_ms = write_silence_wav(tail_path, tail_pause_ms, sample_rate=sample_rate)
    wav_parts.append(tail_path)
    segments.append(
        {
            "kind": "tail_pause",
            "speaker": "silence",
            "tts_mode": "silence",
            "text": "",
            "start_ms": cursor_ms,
            "end_ms": cursor_ms + t_ms,
            "duration_ms": t_ms,
        }
    )
    cursor_ms += t_ms

    timeline_wav = scene_dir / "timeline.wav"
    total_ms = concat_wavs(wav_parts, timeline_wav, sample_rate=sample_rate)

    manifest = {
        "story_id": window.get("story_id", "story_01"),
        "scene_id": scene_id,
        "selected_branch": branch,
        "sample_rate": sample_rate,
        "total_duration_ms": total_ms,
        "segments": segments,
    }
    timeline_json = scene_dir / "timeline.json"
    timeline_json.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return timeline_json


def main() -> None:
    windows_path = Path("output/story_windows.json")
    voice_map_path = Path("audio_sync/voice_map.json")

    if not windows_path.exists():
        raise SystemExit("پہلے python -m story_engine.window_builder چلائیں۔")

    windows = json.loads(windows_path.read_text(encoding="utf-8"))
    voice_map = json.loads(voice_map_path.read_text(encoding="utf-8"))

    built = [build_scene_timeline(w, voice_map) for w in windows]
    print(f"Built {len(built)} scene timeline(s): {[str(p) for p in built]}")


if __name__ == "__main__":
    main()
