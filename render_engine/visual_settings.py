from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

DEFAULT_CONFIG_PATH = Path(__file__).resolve().parent.parent / "config" / "visual_display.json"


def load_visual_settings(config_path: Path | None = None) -> dict[str, Any]:
    path = config_path or DEFAULT_CONFIG_PATH
    data = json.loads(path.read_text(encoding="utf-8"))

    mode_override = os.getenv("ALINGO_VISUAL_MODE", "").strip()
    if mode_override:
        data["active_mode"] = mode_override

    profile_override = os.getenv("ALINGO_QUALITY_PROFILE", "").strip()
    if profile_override and profile_override in data.get("profiles", {}):
        data["default_quality_profile"] = profile_override

    return data


def resolve_profile(settings: dict[str, Any], profile_name: str | None = None) -> dict[str, Any]:
    profiles = settings.get("profiles") or {}
    name = profile_name or settings.get("default_quality_profile") or "medium"
    return dict(profiles.get(name) or profiles.get("medium") or {
        "width": 1280, "height": 720, "fps": 25, "crf": 22, "preset": "veryfast"
    })


def resolve_speaker_asset(scene_dir: Path, speaker: str, settings: dict[str, Any]) -> Path | None:
    speakers = settings.get("speakers") or {}
    cfg = speakers.get(speaker) or {}
    rel_asset = cfg.get("asset")
    if rel_asset:
        candidate = scene_dir / rel_asset
        if candidate.is_file() and candidate.stat().st_size > 0:
            return candidate
    return None
