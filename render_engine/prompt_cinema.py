from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import wave
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def _detect_scenes(output_dir: Path) -> list[str]:
    if not output_dir.is_dir():
        return []
    return sorted(
        p.name
        for p in output_dir.iterdir()
        if p.is_dir() and re.fullmatch(r"sc_\d+", p.name)
    )


def _next_scene_id(output_dir: Path) -> str:
    scenes = _detect_scenes(output_dir)
    if not scenes:
        return "sc_001"
    nums = [int(s.split("_", 1)[1]) for s in scenes]
    return f"sc_{max(nums) + 1:03d}"


def _write_tone_wav(path: Path, duration_sec: float, freq_hz: float, sample_rate: int = 22050) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if shutil.which("ffmpeg"):
        res = subprocess.run(
            [
                "ffmpeg", "-y",
                "-f", "lavfi",
                "-i", f"sine=frequency={freq_hz}:sample_rate={sample_rate}:duration={duration_sec:.2f}",
                "-af", "volume=0.04,afade=t=in:d=0.15,afade=t=out:st=" + f"{max(0.1, duration_sec - 0.25):.2f}:d=0.25",
                "-ac", "1",
                str(path),
            ],
            capture_output=True,
            text=True,
        )
        if res.returncode == 0 and path.is_file() and path.stat().st_size > 44:
            return

    frames = int(sample_rate * duration_sec)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(b"\x00\x00" * frames)


def _try_termux_tts_wav(text: str, out_wav: Path, fallback_freq: float, dur: float) -> None:
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    tmp_audio = out_wav.with_suffix(".tts_raw.mp3")
    if shutil.which("termux-tts-speak") and shutil.which("ffmpeg"):
        # Note: termux-tts-speak plays on device speaker; keep optional via env flag
        if os.getenv("ALINGO_USE_TERMUX_TTS", "").strip() == "1":
            subprocess.run(["termux-tts-speak", text], check=False, timeout=20)
    _write_tone_wav(out_wav, duration_sec=dur, freq_hz=fallback_freq)
    if tmp_audio.exists():
        tmp_audio.unlink(missing_ok=True)


def _split_dialogue(prompt: str) -> tuple[str, str]:
    cleaned = " ".join(prompt.strip().split())
    parts = [p.strip() for p in re.split(r"[؟?!۔.\n]+", cleaned) if p.strip()]
    if len(parts) >= 2:
        return parts[0], parts[1]
    line_a = cleaned or "کیا ہم سچ کا سامنا کریں گے؟"
    line_b = "ہر لفظ کا وزن پچھلے اور اگلے منظر سے جڑا ہے۔"
    return line_a, line_b


def _ensure_scene_audio_and_timeline(scene_id: str, prompt: str) -> Path:
    output_dir = REPO_ROOT / "output"
    scene_dir = output_dir / scene_id
    seg_dir = scene_dir / "segments"
    assets_dir = scene_dir / "assets"
    seg_dir.mkdir(parents=True, exist_ok=True)
    assets_dir.mkdir(parents=True, exist_ok=True)

    # Copy shared logo if missing
    for logo_candidate in (
        output_dir / "assets" / "Cinema.logo.jpg",
        REPO_ROOT / "assets" / "Cinema.logo.jpg",
    ):
        dst_logo = assets_dir / "Cinema.logo.jpg"
        if logo_candidate.is_file() and not dst_logo.is_file():
            shutil.copy2(logo_candidate, dst_logo)
            break

    line_girl, line_boy = _split_dialogue(prompt)
    wav_girl = seg_dir / "00_line_audio.wav"
    wav_boy = seg_dir / "01_response_audio.wav"

    if not wav_girl.is_file():
        _try_termux_tts_wav(line_girl, wav_girl, fallback_freq=520.0, dur=5.5)
    if not wav_boy.is_file():
        _try_termux_tts_wav(line_boy, wav_boy, fallback_freq=340.0, dur=4.0)

    timeline_wav = scene_dir / "timeline.wav"
    if not timeline_wav.is_file() and shutil.which("ffmpeg"):
        list_txt = scene_dir / "_auto_concat.txt"
        list_txt.write_text(
            f"file '{wav_girl.resolve()}'\nfile '{wav_boy.resolve()}'\n",
            encoding="utf-8",
        )
        subprocess.run(
            ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(list_txt), "-c", "copy", str(timeline_wav)],
            capture_output=True,
            text=True,
        )
        list_txt.unlink(missing_ok=True)

    timeline_json = scene_dir / "timeline.json"
    if not timeline_json.is_file():
        payload = {
            "scene_id": scene_id,
            "source_prompt": prompt.strip(),
            "segments": [
                {"id": "00_line_audio", "speaker": "girl", "role": "female_lead", "text": line_girl, "mood": "dramatic"},
                {"id": "01_response_audio", "speaker": "boy", "role": "male_lead", "text": line_boy, "mood": "dramatic"},
            ],
        }
        timeline_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    return scene_dir


def _fix_reel_relative_paths(reel_path: Path) -> None:
    if not reel_path.is_file():
        return
    src = reel_path.read_text(encoding="utf-8")
    fixed = (
        src.replace("output/output/", "output/")
        .replace("./output/sc_", "sc_")
        .replace('"output/sc_', '"sc_')
        .replace("'output/sc_", "'sc_")
    )
    if fixed != src:
        reel_path.write_text(fixed, encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Single-prompt video & portrait generator for Alingo Cinema")
    parser.add_argument("--prompt", default="", help="Urdu or English prompt; defaults to my_script.txt if omitted")
    parser.add_argument("--scene-id", default="", help="Target scene ID (e.g. sc_003) or 'auto' for next scene")
    parser.add_argument("--new-scene", action="store_true", help="Always create the next sc_XXX scene from prompt")
    parser.add_argument("--quality-profile", default="medium", choices=["low", "medium", "high", "ultra"])
    parser.add_argument("--generate-portraits", action="store_true", help="Call ALINGO_DIFFUSION_URL for character assets")
    parser.add_argument("--skip-reel-run", action="store_true", help="Skip run_reel.py and reuse existing scenes")
    args = parser.parse_args()

    script_file = REPO_ROOT / "my_script.txt"
    prompt_text = args.prompt.strip()
    if prompt_text:
        script_file.write_text(prompt_text + "\n", encoding="utf-8")
        print(f"Updated {script_file}")
    elif script_file.is_file():
        prompt_text = script_file.read_text(encoding="utf-8").strip()
    if not prompt_text:
        raise SystemExit("Provide --prompt or populate my_script.txt first.")

    output_dir = REPO_ROOT / "output"
    output_dir.mkdir(parents=True, exist_ok=True)

    if not args.skip_reel_run:
        run_reel = REPO_ROOT / "run_reel.py"
        if run_reel.is_file():
            res = subprocess.run([sys.executable, str(run_reel)], check=False)
            if res.returncode != 0:
                print(f"Warning: run_reel.py exited with {res.returncode}; continuing with scene builder")

    if args.scene_id and args.scene_id != "auto":
        target_scene = args.scene_id
    elif args.new_scene:
        target_scene = _next_scene_id(output_dir)
    else:
        scenes = _detect_scenes(output_dir)
        target_scene = scenes[-1] if scenes else "sc_001"

    _ensure_scene_audio_and_timeline(target_scene, prompt_text)
    scenes_to_render = [target_scene] if args.new_scene or args.scene_id else (_detect_scenes(output_dir) or [target_scene])

    for scene_id in scenes_to_render:
        cmd = [
            sys.executable, "-m", "render_engine.auto_reel",
            "--scene-id", scene_id,
            "--quality-profile", args.quality_profile,
        ]
        if args.generate_portraits and os.getenv("ALINGO_DIFFUSION_URL", "").strip():
            cmd.append("--generate-portraits")
        subprocess.run(cmd, check=True)

    _fix_reel_relative_paths(output_dir / "cinema_reel.html")
    print("Pipeline complete for scenes:", ", ".join(scenes_to_render))


if __name__ == "__main__":
    main()
