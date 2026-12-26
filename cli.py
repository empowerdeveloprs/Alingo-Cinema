import argparse
import json
from pathlib import Path

from audio_sync.timeline import build_timeline, export_manifest, render_timeline_wav
from drama_engine.resolver import resolve_reaction
from renderer.preview_html import build_html_preview
from renderer.storyboard import render_storyboard


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run Alingo Video Maker pipeline for a single scene."
    )
    parser.add_argument(
        "--scene",
        type=Path,
        default=Path("samples/demo_scene.json"),
        help="Path to scene JSON file",
    )
    parser.add_argument(
        "--character",
        type=Path,
        default=Path("character_rigs/sample_character.json"),
        help="Path to listener character JSON file",
    )
    parser.add_argument(
        "--out-root",
        type=Path,
        default=Path("output"),
        help="Root output directory",
    )
    parser.add_argument(
        "--line-wav",
        type=Path,
        default=None,
        help="Optional WAV file for speaker line",
    )
    parser.add_argument(
        "--response-wav",
        type=Path,
        default=None,
        help="Optional WAV file for listener response",
    )
    parser.add_argument(
        "--force-branch",
        choices=["branch_bitter", "branch_grace"],
        default=None,
        help="Override resolver and force a specific reaction branch",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    scene = json.loads(args.scene.read_text(encoding="utf-8"))
    character = json.loads(args.character.read_text(encoding="utf-8"))

    listener_state = character.get("state", character)
    resolved = resolve_reaction(scene, listener_state)

    if args.force_branch:
        resolved = {
            "selected": args.force_branch,
            "data": scene["reaction_branches"][args.force_branch],
        }

    scene_id = scene.get("scene_id", args.scene.stem)
    out_dir = args.out_root / scene_id
    out_dir.mkdir(parents=True, exist_ok=True)

    segments = build_timeline(
        scene,
        resolved,
        line_wav=str(args.line_wav) if args.line_wav else None,
        response_wav=str(args.response_wav) if args.response_wav else None,
    )

    wav_path = render_timeline_wav(segments, out_dir / "timeline.wav")
    manifest_path = out_dir / "timeline.json"
    export_manifest(segments, resolved["selected"], manifest_path)

    story_info = render_storyboard(manifest_path, out_dir)
    preview_path = build_html_preview(manifest_path, args.scene, out_dir / "preview.html")

    print(f"Scene:    {scene_id}")
    print(f"Branch:   {resolved['selected']}")
    print(f"WAV:      {wav_path}")
    print(f"Manifest: {manifest_path}")
    print(f"Strip:    {story_info['storyboard_strip']}")
    print(f"Preview:  {preview_path}")


if __name__ == "__main__":
    main()
