from __future__ import annotations

import argparse
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from render_engine.auto_prompts import build_scene_prompts


def _load_gpu_backend():
    path = REPO_ROOT / "remote-gpu-worker" / "gpu_backend.py"
    spec = importlib.util.spec_from_file_location("gpu_backend", path)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


def main() -> None:
    parser = argparse.ArgumentParser(description="Auto prompts -> portraits -> dialogue reel")
    parser.add_argument("--scene-id", default="sc_001")
    parser.add_argument("--quality-profile", default="medium")
    parser.add_argument("--generate-portraits", action="store_true")
    parser.add_argument("--skip-url-update", action="store_true")
    args = parser.parse_args()

    scene_dir = REPO_ROOT / "output" / args.scene_id
    scene_dir.mkdir(parents=True, exist_ok=True)

    prompts_data = build_scene_prompts(scene_dir, args.quality_profile)
    prompts_file = scene_dir / "auto_prompts.json"
    prompts_file.write_text(json.dumps(prompts_data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Saved auto prompts -> {prompts_file}")

    if args.generate_portraits and os.getenv("ALINGO_DIFFUSION_URL", "").strip():
        gpu_mod = _load_gpu_backend()
        flat_prompts = {spk: cfg["prompt"] for spk, cfg in prompts_data.items()}
        saved = gpu_mod.generate_character_portraits(scene_dir, prompts=flat_prompts)
        print("Generated portraits:", saved)

    script_path = Path(os.getenv("PREFIX", "/data/data/com.termux/files/usr")) / "tmp" / "build_dialogue_reel.py"
    subprocess.run(
        [sys.executable, str(script_path), "--scene-id", args.scene_id, "--quality-profile", args.quality_profile],
        check=True,
    )

    if not args.skip_url_update:
        rel_mp4 = f"output/{args.scene_id}/{args.scene_id}_dialogue_reel.mp4"
        subprocess.run(
            [sys.executable, "-m", "render_engine.set_video_url", "--scene-id", args.scene_id, "--video-url", rel_mp4],
            check=False,
        )


if __name__ == "__main__":
    main()
