from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from render_engine.visual_settings import load_visual_settings, resolve_profile


def _read_timeline_lines(scene_dir: Path) -> list[dict[str, str]]:
    tjson = scene_dir / "timeline.json"
    if not tjson.is_file():
        return []
    try:
        data = json.loads(tjson.read_text(encoding="utf-8"))
    except Exception:
        return []
    items = data.get("segments") if isinstance(data, dict) else data
    if not isinstance(items, list):
        return []
    out: list[dict[str, str]] = []
    for item in items:
        if isinstance(item, dict):
            out.append({
                "speaker": str(item.get("speaker") or item.get("role") or "").strip().lower(),
                "text": str(item.get("text") or item.get("line") or item.get("prompt") or "").strip(),
                "mood": str(item.get("mood") or item.get("emotion") or "dramatic").strip(),
            })
    return out


def build_scene_prompts(
    scene_dir: Path,
    quality_profile: str | None = None,
) -> dict[str, dict[str, Any]]:
    settings = load_visual_settings()
    profile = resolve_profile(settings, quality_profile)
    lines = _read_timeline_lines(scene_dir)

    by_speaker: dict[str, list[str]] = {"girl": [], "boy": []}
    moods: dict[str, str] = {"girl": "dramatic", "boy": "dramatic"}

    for idx, entry in enumerate(lines):
        spk = entry["speaker"]
        if spk not in ("girl", "boy"):
            spk = "girl" if idx % 2 == 0 else "boy"
        if entry["text"]:
            by_speaker[spk].append(entry["text"])
        if entry["mood"]:
            moods[spk] = entry["mood"]

    scene_name = scene_dir.name
    base_style = (
        f"cinematic drama frame for {scene_name}, {profile['width']}x{profile['height']} framing, "
        "sharp focus, natural skin texture, clean composition, no text or watermarks"
    )

    prompts: dict[str, dict[str, Any]] = {}
    for speaker, lighting in (
        ("girl", "warm rim light, soft key light, expressive eyes"),
        ("boy", "cool rim light, crisp shadows, composed expression"),
    ):
        context = " / ".join(by_speaker[speaker][-2:]) if by_speaker[speaker] else f"{speaker} speaking in scene"
        prompts[speaker] = {
            "prompt": f"portrait of {speaker}, {moods[speaker]} mood, {lighting}, {base_style}, context: {context}",
            "width": int(profile["width"]),
            "height": int(profile["height"]),
        }
    return prompts


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Build auto prompts from scene timeline")
    parser.add_argument("--scene-id", default="sc_001")
    parser.add_argument("--quality-profile", default="")
    args = parser.parse_args()

    scene_path = Path("output") / args.scene_id
    payload = build_scene_prompts(scene_path, args.quality_profile or None)
    print(json.dumps(payload, ensure_ascii=False, indent=2))
