import argparse
import json
from pathlib import Path

from audio_sync.timeline import build_timeline, export_manifest, render_timeline_wav
from drama_engine.resolver import resolve_reaction
from renderer.preview_html import build_html_preview
from renderer.storyboard import render_storyboard

STATE_DELTAS = {
    "branch_bitter": {
        "pride": +0.15,
        "trust": -0.20,
        "empathy": -0.15,
        "fatigue": +0.15,
    },
    "branch_grace": {
        "pride": -0.10,
        "trust": +0.15,
        "empathy": +0.15,
        "fatigue": +0.05,
    },
}


def _clamp01(value: float) -> float:
    return round(max(0.0, min(1.0, float(value))), 4)


def validate_scene(scene: dict, schema_path: Path) -> None:
    if not schema_path.exists():
        raise FileNotFoundError(f"Schema not found: {schema_path}")

    schema = json.loads(schema_path.read_text(encoding="utf-8"))

    try:
        import jsonschema  # type: ignore
        jsonschema.validate(instance=scene, schema=schema)
        return
    except ImportError:
        pass

    required = schema.get("required", [])
    missing = [k for k in required if k not in scene]
    if missing:
        raise ValueError(f"Scene JSON missing required fields: {', '.join(missing)}")

    score = scene.get("bitter_score")
    if not isinstance(score, (int, float)) or isinstance(score, bool) or not (0.0 <= score <= 1.0):
        raise ValueError("bitter_score must be a number between 0 and 1")

    branches = scene.get("reaction_branches")
    if not isinstance(branches, dict):
        raise ValueError("reaction_branches must be an object")

    for branch_name in ("branch_bitter", "branch_grace"):
        if branch_name not in branches or not isinstance(branches[branch_name], dict):
            raise ValueError(f"reaction_branches missing '{branch_name}' object")


def update_character_state(character: dict, selected_branch: str) -> dict:
    updated = json.loads(json.dumps(character, ensure_ascii=False))
    has_wrapper = isinstance(updated.get("state"), dict)
    state = updated["state"] if has_wrapper else updated

    deltas = STATE_DELTAS.get(selected_branch, {})
    for key, delta in deltas.items():
        base = float(state.get(key, 0.5))
        state[key] = _clamp01(base + delta)

    if has_wrapper:
        updated["state"] = state
    updated["last_branch"] = selected_branch
    return updated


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
        "--schema",
        type=Path,
        default=Path("schemas/scene_schema.json"),
        help="Path to JSON schema file",
    )
    parser.add_argument(
        "--skip-validate",
        action="store_true",
        help="Skip schema validation",
    )
    parser.add_argument(
        "--character",
        type=Path,
        default=Path("character_rigs/sample_character.json"),
        help="Path to listener character JSON file",
    )
    parser.add_argument(
        "--next-character-out",
        type=Path,
        default=None,
        help="Optional path to save updated character JSON for the next scene",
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

    if not args.skip_validate:
        validate_scene(scene, args.schema)

    for flag_name, wav_arg in (("--line-wav", args.line_wav), ("--response-wav", args.response_wav)):
        if wav_arg is not None and not wav_arg.exists():
            print(f"Warning: {flag_name} not found at {wav_arg}; using silence fallback.")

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

    next_char_path = None
    if args.next_character_out:
        updated_char = update_character_state(character, resolved["selected"])
        args.next_character_out.parent.mkdir(parents=True, exist_ok=True)
        args.next_character_out.write_text(
            json.dumps(updated_char, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        next_char_path = args.next_character_out

    print(f"Scene:         {scene_id}")
    print(f"Branch:        {resolved['selected']}")
    print(f"WAV:           {wav_path}")
    print(f"Manifest:      {manifest_path}")
    print(f"Strip:         {story_info['storyboard_strip']}")
    print(f"Preview:       {preview_path}")
    if next_char_path:
        print(f"NextCharacter: {next_char_path}")


if __name__ == "__main__":
    main()
