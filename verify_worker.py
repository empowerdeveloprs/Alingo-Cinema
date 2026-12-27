from __future__ import annotations

import argparse
import json
import os
import urllib.error
import urllib.request
from pathlib import Path


def _req(
    url: str,
    *,
    method: str = "GET",
    data: bytes | None = None,
    content_type: str | None = None,
    token: str = "",
    timeout: int = 60,
) -> tuple[int, dict[str, str], bytes]:
    headers: dict[str, str] = {}
    if content_type:
        headers["Content-Type"] = content_type
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
         with urllib.request.urlopen(req, timeout=timeout) as resp:
            resp_headers = {k.lower(): v for k, v in resp.headers.items()}
            body = b"" if method == "HEAD" else resp.read()
            return resp.status, resp_headers, body
    except urllib.error.HTTPError as exc:
        err_headers = {k.lower(): v for k, v in exc.headers.items()} if exc.headers else {}
        body = b"" if method == "HEAD" else exc.read()
        return exc.code, err_headers, body


def _extract_video_urls(payload: object) -> list[tuple[str, str]]:
    found: list[tuple[str, str]] = []
    if isinstance(payload, dict):
        if isinstance(payload.get("video_url"), str) and payload["video_url"].strip():
            found.append((str(payload.get("scene_id") or "scene"), payload["video_url"].strip()))
        results = payload.get("results")
        if isinstance(results, list):
            for idx, item in enumerate(results):
                if isinstance(item, dict) and isinstance(item.get("video_url"), str) and item["video_url"].strip():
                    sid = str(item.get("scene_id") or f"scene_{idx}")
                    found.append((sid, item["video_url"].strip()))
    return found


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify Alingo GPU Worker upload, render, HEAD, and MP4 download")
    parser.add_argument("--base-url", default=os.environ.get("ALINGO_WORKER_BASE_URL", "http://127.0.0.1:8090"))
    parser.add_argument("--token", default=os.environ.get("ALINGO_HUMAN_RENDER_TOKEN", ""))
    parser.add_argument("--scene-id", default="sc_001")
    parser.add_argument("--quality-profile", default="low")
    parser.add_argument("--wav", default="")
    parser.add_argument("--download-dir", default=str(Path(os.environ.get("PREFIX", "/tmp")) / "tmp/worker_downloads"))
    args = parser.parse_args()

    base = args.base_url.rstrip("/")
    status, _, body = _req(f"{base}/", token=args.token, timeout=15)
    print(f"GET / -> {status}: {body.decode('utf-8', errors='replace')}")

    wav_path = Path(args.wav) if args.wav else Path(f"output/{args.scene_id}/timeline.wav")
    if wav_path.is_file() and wav_path.stat().st_size > 0:
        wav_bytes = wav_path.read_bytes()
        upload_id = f"aud_{args.scene_id}"
        u_status, _, u_body = _req(
            f"{base}/v1/uploads/audio?upload_id={upload_id}",
            method="POST",
            data=wav_bytes,
            content_type="application/octet-stream",
            token=args.token,
            timeout=120,
        )
        print(f"POST /v1/uploads/audio ({wav_path}) -> {u_status}: {u_body.decode('utf-8', errors='replace')}")
        job: dict[str, object] = {
            "scene_id": args.scene_id,
            "identity_mode": "synthetic_non_real",
            "audio_upload_id": upload_id,
            "duration_sec": 3,
        }
    else:
        print(f"WAV not found at {wav_path}; testing silence fallback")
        job = {
            "scene_id": args.scene_id,
            "identity_mode": "synthetic_non_real",
            "duration_sec": 3,
        }

    payload = json.dumps({
        "branch": "branch_grace",
        "quality_profile": args.quality_profile,
        "jobs": [job],
    }).encode("utf-8")

    r_status, _, r_body = _req(
        f"{base}/v1/human-scenes",
        method="POST",
        data=payload,
        content_type="application/json",
        token=args.token,
        timeout=180,
    )
    r_text = r_body.decode("utf-8", errors="replace")
    print(f"POST /v1/human-scenes -> {r_status}: {r_text}")

    try:
        parsed = json.loads(r_text)
    except Exception:
        parsed = {}

    video_items = _extract_video_urls(parsed)
    if not video_items:
        print("WARN: No video_url found in render response; skipping HEAD/download checks")
        return

    dl_dir = Path(args.download_dir)
    dl_dir.mkdir(parents=True, exist_ok=True)

    for sid, video_url in video_items:
        h_status, h_headers, _ = _req(video_url, method="HEAD", token=args.token, timeout=30)
        ctype = h_headers.get("content-type", "")
        clen = h_headers.get("content-length", "")
        print(f"HEAD {video_url} -> {h_status} (content-type={ctype}, content-length={clen})")

        g_status, g_headers, mp4_bytes = _req(video_url, method="GET", token=args.token, timeout=180)
        out_file = dl_dir / f"{sid}.mp4"
        out_file.write_bytes(mp4_bytes)
        has_ftyp = b"ftyp" in mp4_bytes[:32]
        print(
            f"GET  {video_url} -> {g_status} saved={out_file} "
            f"bytes={len(mp4_bytes)} content-type={g_headers.get('content-type', '')} mp4_ftyp={has_ftyp}"
        )


if __name__ == "__main__":
    main()
