from __future__ import annotations

import json
from pathlib import Path

from renderer.preview_html import build_html_preview


def sync_previews_from_jobs(
    jobs_path: Path = Path("output/human_render_jobs.json"),
    scene_path: Path = Path("samples/demo_scene.json"),
    output_root: Path = Path("output"),
) -> list[Path]:
    if not jobs_path.exists():
        raise FileNotFoundError(f"Jobs file not found: {jobs_path}")

    jobs = json.loads(jobs_path.read_text(encoding="utf-8"))
    updated: list[Path] = []

    for job in jobs:
        scene_id = job.get("scene_id", "sc_001")
        video_url = job.get("video_url")
        manifest_path = output_root / scene_id / "timeline.json"
        out_html = output_root / scene_id / "preview.html"

        if not manifest_path.exists():
            continue

        built = build_html_preview(
            manifest_path=manifest_path,
            scene_path=scene_path,
            out_html=out_html,
            video_url=video_url,
        )
        updated.append(built)

    return updated


def main() -> None:
    pages = sync_previews_from_jobs()
    print(f"Synced {len(pages)} preview page(s): {[str(p) for p in pages]}")


if __name__ == "__main__":
    main()
