from __future__ import annotations

import argparse
import json
from pathlib import Path

from audio_sync.timeline_builder import build_scene_timeline
from render_engine.human_director import dispatch_remote_jobs
from render_engine.sync_preview import sync_previews_from_jobs
from renderer.multi_preview import build_multi_scene_reel
from story_engine.window_builder import build_sliding_windows
from story_engine.llm_writer import write_scenes
from story_engine.script_reader import read_script


def main() -> None:
    parser = argparse.ArgumentParser(description="Alingo Cinema end-to-end reel runner")
    parser.add_argument("--story-file", type=Path, help="Optional path to a UTF-8 story text file")
    parser.add_argument("--branch", default="branch_grace", choices=["branch_grace", "branch_bitter"], help="Drama branch (branch_grace or branch_bitter)")
    parser.add_argument("--voice-map", type=Path, default=Path("audio_sync/voice_map.json"))
    parser.add_argument("--skip-audio", action="store_true", help="Skip WAV/timeline synthesis")
    parser.add_argument("--skip-sync", action="store_true", help="Skip syncing per-scene preview.html files")
    parser.add_argument("--prompt", help="One-line idea; an LLM writes the script")
    parser.add_argument("--script", type=Path, help="Your own script file")
    args = parser.parse_args()
    if args.script:
        args.skip_sync = True
    if args.prompt:
        args.skip_sync = True

    if args.story_file:
        story_text = args.story_file.read_text(encoding="utf-8")
    else:
        story_text = (
            "رات کی بارش میں زین پرانے خط کے ساتھ صحن میں کھڑا رہا۔\n\n"
            "سارا دروازے پر آئی تو اس کی آنکھوں میں سوال تھا مگر لہجہ ٹھہرا ہوا تھا۔\n\n"
            "صبح کی روشنی میں دونوں نے فیصلہ کیا کہ ادھوری بات ختم ہونی چاہیے۔"
        )

    output_root = Path("output")
    output_root.mkdir(parents=True, exist_ok=True)

    # 1. 2-paragraph sliding windows
    windows = read_script(args.script.read_text(encoding="utf-8-sig")) if args.script else write_scenes(args.prompt) if args.prompt else build_sliding_windows(story_text)
    win_path = output_root / "story_windows.json"
    win_path.write_text(json.dumps(windows, ensure_ascii=False, indent=2), encoding="utf-8")

    # 2. Automatic audio & timeline synthesis
    timelines: list[Path] = []
    if not args.skip_audio:
        voice_map = (
            json.loads(args.voice_map.read_text(encoding="utf-8"))
            if args.voice_map.exists()
            else {"sample_rate": 22050, "micro_pause_ms": 450, "tail_pause_ms": 800, "voices": {}}
        )
        timelines = [
            build_scene_timeline(w, voice_map=voice_map, output_root=output_root, branch=args.branch)
            for w in windows
        ]

    # 3. Synthetic human render jobs
    jobs = dispatch_remote_jobs(windows, branch=args.branch)
    jobs_path = output_root / "human_render_jobs.json"
    jobs_path.write_text(json.dumps(jobs, ensure_ascii=False, indent=2), encoding="utf-8")

    # 4. Sync per-scene preview.html when timeline.json exists
    synced_pages: list[Path] = []
    if not args.skip_sync:
        scene_sample = Path("samples/demo_scene.json")
        if scene_sample.exists() and (output_root / "sc_001" / "timeline.json").exists():
            synced_pages = sync_previews_from_jobs(
                jobs_path=jobs_path,
                scene_path=scene_sample,
                output_root=output_root,
            )

    # 5. Build multi-scene reel
    reel_path = build_multi_scene_reel(
        jobs_path=jobs_path,
        windows_path=win_path,
        out_html=output_root / "cinema_reel.html",
    )
    print(
        f"Windows: {len(windows)} | Timelines: {len(timelines)} | "
        f"Jobs: {len(jobs)} | Synced: {len(synced_pages)} | Reel: {reel_path}"
    )


if __name__ == "__main__":
    main()
