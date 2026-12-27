from __future__ import annotations

import argparse
import json
import os
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any


def _merge_results_into_jobs(jobs: list[dict[str, Any]], body: Any) -> list[dict[str, Any]] | None:
    if not isinstance(body, dict):
        return None
    results = body.get("results")
    if not isinstance(results, list):
        return None
    by_scene = {
        str(r["scene_id"]): r
        for r in results
        if isinstance(r, dict) and r.get("scene_id")
    }
    for j in jobs:
        remote = by_scene.get(str(j.get("scene_id", "")))
        if remote:
            for key in ("status", "video_url", "audio_mode", "visual_mode", "quality_profile", "resolution", "fps", "error"):
                if remote.get(key) is not None:
                    j[key] = remote[key]
        else:
            j["status"] = "remote_accepted"
            j["remote_response"] = body
    return jobs


def build_human_job(
    window: dict[str, Any],
    branch: str = "branch_grace",
    quality_profile: str = "medium",
) -> dict[str, Any]:
    mood = window.get("location", {}).get("mood", "dramatic")
    framing = "medium_two_shot" if len(window.get("characters", [])) >= 2 else "medium_closeup"
    lighting = (
        "rain_rim_key"
        if "tense" in mood or "night" in window.get("location", {}).get("time_of_day", "")
        else "soft_cinema_key"
    )

    actors = [
        {
            "actor_id": ch.get("id", "art_actor"),
            "identity_mode": "synthetic_non_real",
            "outfit_id": ch.get("outfit_id", "coat_dark"),
            "expression": ch.get("expression", "composed" if branch == "branch_grace" else "guarded"),
            "wardrobe_demand": f"{ch.get('outfit_id', 'coat_dark')} fitted for {window.get('location', {}).get('name', 'scene')}",
        }
        for ch in window.get("characters", [])
    ]

    scene_id = str(window.get("scene_id", "sc_001"))
    return {
        "job_type": "synthetic_human_scene_v1",
        "story_id": window.get("story_id", "story_01"),
        "scene_id": scene_id,
        "identity_mode": "synthetic_non_real",
        "quality_profile": quality_profile,
        "timeline_wav": str(Path("output") / scene_id / "timeline.wav"),
        "paragraph_range": window.get("paragraph_range", [1, 2]),
        "branch": branch,
        "camera": {
            "framing": framing,
            "lighting": lighting,
            "location": window.get("location", {}),
        },
        "actors": actors,
        "video_prompt": window.get("video_prompt", ""),
        "dialogue": window.get("dialogue", []),
        "qa_beats": window.get("qa_beats", []),
    }


def _upload_wav_direct(upload_url: str, wav_path: Path, token: str, timeout_s: int) -> dict[str, Any] | None:
    data = wav_path.read_bytes()
    headers = {
        "Content-Type": "application/octet-stream",
        "Content-Length": str(len(data)),
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(upload_url, data=data, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=timeout_s) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _attach_remote_audio(job: dict[str, Any], endpoint_url: str, token: str, timeout_s: int) -> None:
    rel_wav = job.get("timeline_wav")
    if not isinstance(rel_wav, str) or not rel_wav.strip():
        return
    wav_path = Path(rel_wav)
    if not wav_path.is_file() or wav_path.stat().st_size <= 44:
        return

    mode = os.environ.get("ALINGO_AUDIO_UPLOAD_MODE", "direct").strip().lower()
    base_origin = endpoint_url.split("/v1/", 1)[0].rstrip("/")
    scene_id = str(job.get("scene_id", "sc_001"))

    try:
        if mode == "presigned":
            presign_url = f"{base_origin}/v1/uploads/presign"
            body = json.dumps({"scene_id": scene_id, "filename": wav_path.name}).encode("utf-8")
            headers = {"Content-Type": "application/json"}
            if token:
                headers["Authorization"] = f"Bearer {token}"
            req = urllib.request.Request(presign_url, data=body, headers=headers, method="POST")
            with urllib.request.urlopen(req, timeout=timeout_s) as resp:
                meta = json.loads(resp.read().decode("utf-8"))
            upload_url = meta.get("upload_url", "")
            if meta.get("mode") == "presigned_put" and upload_url:
                put_req = urllib.request.Request(
                    upload_url,
                    data=wav_path.read_bytes(),
                    headers={"Content-Type": "audio/wav"},
                    method="PUT",
                )
                with urllib.request.urlopen(put_req, timeout=timeout_s):
                    pass
                if meta.get("public_url"):
                    job["audio_url"] = meta["public_url"]
                if meta.get("audio_upload_id"):
                    job["audio_upload_id"] = meta["audio_upload_id"]
                return
            upload_url = upload_url or f"{base_origin}/v1/uploads/audio"
        else:
            upload_url = os.environ.get("ALINGO_AUDIO_UPLOAD_URL", f"{base_origin}/v1/uploads/audio").strip()

        upload_id = f"aud_{scene_id}"
        sep = "&" if "?" in upload_url else "?"
        res = _upload_wav_direct(f"{upload_url}{sep}upload_id={upload_id}", wav_path, token, timeout_s)
        if isinstance(res, dict):
            if res.get("audio_upload_id"):
                job["audio_upload_id"] = res["audio_upload_id"]
            if res.get("audio_url"):
                job["audio_url"] = res["audio_url"]
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        job["audio_upload_error"] = str(exc)


def dispatch_remote_jobs(
    windows: list[dict[str, Any]],
    endpoint_url: str | None = None,
    api_token: str | None = None,
    branch: str = "branch_grace",
    quality_profile: str | None = None,
    timeout_s: int = 60,
) -> list[dict[str, Any]]:
    profile = (quality_profile or os.environ.get("ALINGO_QUALITY_PROFILE", "medium")).strip().lower()
    jobs = [build_human_job(w, branch=branch, quality_profile=profile) for w in windows]
    url = (endpoint_url or os.environ.get("ALINGO_HUMAN_RENDER_URL", "")).strip()
    token = (api_token or os.environ.get("ALINGO_HUMAN_RENDER_TOKEN", "")).strip()

    if not url:
        for j in jobs:
            j["status"] = "queued_offline_payload"
            j["video_url"] = None
        return jobs

    for j in jobs:
        _attach_remote_audio(j, url, token, timeout_s=timeout_s)

    payload = json.dumps({"branch": branch, "quality_profile": profile, "jobs": jobs}, ensure_ascii=False).encode("utf-8")
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"

    req = urllib.request.Request(url, data=payload, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:
            body = json.loads(resp.read().decode("utf-8"))
            merged = _merge_results_into_jobs(jobs, body)
            if merged is not None:
                return merged
            for j in jobs:
                j["status"] = "remote_accepted"
                j["remote_response"] = body
            return jobs
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        if exc.code == 207:
            try:
                body = json.loads(raw)
                merged = _merge_results_into_jobs(jobs, body)
                if merged is not None:
                    return merged
            except json.JSONDecodeError:
                pass
        for j in jobs:
            j["status"] = "fallback_queued"
            j["error"] = f"HTTP {exc.code}: {raw[:300]}"
        return jobs
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        for j in jobs:
            j["status"] = "fallback_queued"
            j["error"] = str(exc)
        return jobs


def main() -> None:
    parser = argparse.ArgumentParser(description="Dispatch Alingo Cinema human render jobs")
    parser.add_argument("--branch", default=os.environ.get("ALINGO_BRANCH", "branch_grace"))
    parser.add_argument("--quality-profile", default=os.environ.get("ALINGO_QUALITY_PROFILE", "medium"))
    parser.add_argument("--width", type=int, default=None)
    parser.add_argument("--height", type=int, default=None)
    parser.add_argument("--fps", type=int, default=None)
    parser.add_argument("--crf", type=int, default=None)
    args = parser.parse_args()

    windows_path = Path("output/story_windows.json")
    if not windows_path.exists():
        raise SystemExit("پہلے python -m story_engine.window_builder چلائیں تاکہ output/story_windows.json بن جائے۔")

    windows = json.loads(windows_path.read_text(encoding="utf-8"))
    results = dispatch_remote_jobs(windows, branch=args.branch, quality_profile=args.quality_profile)

    overrides = {
        k: v for k, v in {
            "width": args.width,
            "height": args.height,
            "fps": args.fps,
            "crf": args.crf,
        }.items() if v is not None
    }
    if overrides:
        for job in results:
            if isinstance(job, dict):
                job["render_config"] = {**job.get("render_config", {}), **overrides}

    out_path = Path("output/human_render_jobs.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Prepared {len(results)} synthetic human render jobs ({args.quality_profile}) -> {out_path}")


if __name__ == "__main__":
    main()
