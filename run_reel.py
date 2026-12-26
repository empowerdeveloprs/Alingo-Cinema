from __future__ import annotations

import argparse
import json
from pathlib import Path

from render_engine.human_director import dispatch_remote_jobs
from render_engine.sync_preview import sync_previews_from_jobs
from renderer.multi_preview import build_multi_scene_reel
from story_engine.window_builder import build_sliding_windows


def main() -> None:
    parser = argparse.ArgumentParser(description="Alingo Cinema end-to-end reel runner")
    parser.add_argument("--story-file", type=Path, help="Optional path to a UTF-8 story text file")
    parser.add_argument("--branch", default="branch_grace", help="Drama branch (branch_grace or branch_bitter)")
    parser.add_argument("--skip-sync", action="store_true", help="Skip syncing per-scene preview.html files")
    args = parser.parse_args()

    if args.story_file:
        story_text = args.story_file.read_text(encoding="utf-8")
    else:
        story_text = (
            "رات کی بارش میں زین پرانے خط کے ساتھ صحن میں کھڑا رہا۔\n\n"
            "سارا دروازے پر آئی تو اس کی آنکھوں میں سوال تھا مگر لہجہ ٹھہرا ہوا تھا۔\n\n"
            "صبح کی روشنی میں دونوں نے فیصلہ کیا کہ ادھوری بات ختم ہونی چاہیے۔"
        )

    windows = build_sliding_windows(story_text)
    win_path = Path("output/story_windows.json")
    win_path.parent.mkdir(parents=True, exist_ok=True)
    win_path.write_text(json.dumps(windows, ensure_ascii=False, indent=2), encoding="utf-8")

    jobs = dispatch_remote_jobs(windows, branch=args.branch)
    jobs_path = Path("output/human_render_jobs.json")
    jobs_path.write_text(json.dumps(jobs, ensure_ascii=False, indent=2), encoding="utf-8")

    synced_pages: list[Path] = []
    if not args.skip_sync:
        scene_sample = Path("samples/demo_scene.json")
        if scene_sample.exists() and Path("output/sc_001/timeline.json").exists():
            synced_pages = sync_previews_from_jobs(jobs_path=jobs_path, scene_path=scene_sample)

    reel_path = build_multi_scene_reel(jobs_path=jobs_path, windows_path=win_path)
    print(f"Windows: {len(windows)} | Jobs: {len(jobs)} | Synced: {len(synced_pages)} | Reel: {reel_path}")


if __name__ == "__main__":
    main()
