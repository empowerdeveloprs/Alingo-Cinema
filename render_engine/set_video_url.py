from __future__ import annotations

import argparse
import json
from pathlib import Path

from render_engine.sync_preview import sync_previews_from_jobs
from renderer.multi_preview import build_multi_scene_reel


def main() -> None:
    parser = argparse.ArgumentParser(description="Attach a remote video_url to a scene job")
    parser.add_argument("--scene-id", required=True, help="Target scene ID, e.g. sc_001")
    parser.add_argument("--video-url", required=True, help="Remote MP4/HLS URL")
    parser.add_argument("--status", default="remote_ready", help="Job status label")
    parser.add_argument("--jobs-file", type=Path, default=Path("output/human_render_jobs.json"))
    args = parser.parse_args()

    if not args.jobs_file.exists():
        raise SystemExit(f"Jobs file not found: {args.jobs_file}")

    jobs = json.loads(args.jobs_file.read_text(encoding="utf-8"))
    matched = False
    for job in jobs:
        if job.get("scene_id") == args.scene_id:
            job["video_url"] = args.video_url
            job["status"] = args.status
            matched = True

    if not matched:
        raise SystemExit(f"Scene not found in {args.jobs_file}: {args.scene_id}")

    args.jobs_file.write_text(json.dumps(jobs, ensure_ascii=False, indent=2), encoding="utf-8")

    scene_sample = Path("samples/demo_scene.json")
    if scene_sample.exists() and Path(f"output/{args.scene_id}/timeline.json").exists():
        sync_previews_from_jobs(jobs_path=args.jobs_file, scene_path=scene_sample)

    reel = build_multi_scene_reel(jobs_path=args.jobs_file)
    print(f"Updated {args.scene_id} -> {args.video_url} | Reel: {reel}")


if __name__ == "__main__":
    main()
