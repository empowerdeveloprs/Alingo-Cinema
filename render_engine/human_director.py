from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any


def build_human_job(window: dict[str, Any], branch: str = "branch_grace") -> dict[str, Any]:
    mood = window.get("location", {}).get("mood", "dramatic")
    framing = "medium_two_shot" if len(window.get("characters", [])) >= 2 else "medium_closeup"
    lighting = "rain_rim_key" if "tense" in mood or "night" in window.get("location", {}).get("time_of_day", "") else "soft_cinema_key"

    actors = []
    for ch in window.get("characters", []):
        actors.append(
            {
                "actor_id": ch.get("id", "art_actor"),
                "identity_mode": "synthetic_non_real",
                "outfit_id": ch.get("outfit_id", "coat_dark"),
                "expression": ch.get("expression", "composed" if branch == "branch_grace" else "guarded"),
                "wardrobe_demand": f"{ch.get('outfit_id', 'coat_dark')} fitted for {window.get('location', {}).get('name', 'scene')}",
            }
        )

    return {
        "job_type": "synthetic_human_scene_v1",
        "story_id": window.get("story_id", "story_01"),
        "scene_id": window.get("scene_id", "sc_001"),
        "paragraph_range": window.get("paragraph_range", [1, 2]),
        "branch": branch,
        "camera": {
            "framing": framing,
            "lighting": lighting,
            "location": window.get("location", {}),
        },
        "actors": actors,
        "dialogue": window.get("dialogue", []),
        "qa_beats": window.get("qa_beats", []),
    }


def dispatch_remote_jobs(
    windows: list[dict[str, Any]],
    endpoint_url: str | None = None,
    api_token: str | None = None,
    branch: str = "branch_grace",
    timeout_s: int = 20,
) -> list[dict[str, Any]]:
    jobs = [build_human_job(w, branch=branch) for w in windows]
    url = endpoint_url or os.environ.get("ALINGO_HUMAN_RENDER_URL", "").strip()
    token = api_token or os.environ.get("ALINGO_HUMAN_RENDER_TOKEN", "").strip()

    if not url:
        for j in jobs:
            j["status"] = "queued_offline_payload"
            j["video_url"] = None
        return jobs

    payload = json.dumps({"branch": branch, "jobs": jobs}, ensure_ascii=False).encode("utf-8")
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"

    req = urllib.request.Request(url, data=payload, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:
            body = json.loads(resp.read().decode("utf-8"))
            results = body.get("results")
            if isinstance(results, list):
                by_scene = {
                    str(r["scene_id"]): r
                    for r in results
                    if isinstance(r, dict) and r.get("scene_id")
                }
                for j in jobs:
                    remote = by_scene.get(str(j.get("scene_id", "")))
                    if remote:
                        for key in ("status", "video_url", "audio_mode", "error"):
                            if remote.get(key) is not None:
                                j[key] = remote[key]
                    else:
                        j["status"] = "remote_accepted"
                        j["remote_response"] = body
                return jobs
            for j in jobs:
                j["status"] = "remote_accepted"
                j["remote_response"] = body
            return jobs
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        for j in jobs:
            j["status"] = "fallback_queued"
            j["error"] = str(exc)
        return jobs


def main() -> None:
    windows_path = Path("output/story_windows.json")
    if not windows_path.exists():
        raise SystemExit("پہلے python -m story_engine.window_builder چلائیں تاکہ output/story_windows.json بن جائے۔")

    windows = json.loads(windows_path.read_text(encoding="utf-8"))
    results = dispatch_remote_jobs(windows)

    out_path = Path("output/human_render_jobs.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Prepared {len(results)} synthetic human render jobs -> {out_path}")


if __name__ == "__main__":
    main()
