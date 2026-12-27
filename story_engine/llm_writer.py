from __future__ import annotations

import json
import os
import urllib.error
import urllib.request

SYSTEM = """You are a screenwriter. Return ONLY JSON, no markdown:
{"scenes":[{"location":{"name":"","time_of_day":"","mood":""},
"characters":[{"id":"art_name","outfit_id":"","expression":""}],
"dialogue":[{"speaker":"art_name","line":""}],
"video_prompt":"English description of action and camera for a video model"}]}
Write 2 to 4 scenes. Dialogue in the language of the user's prompt.
All characters are fictional. No real people, no sexual content."""


def parse_scenes(text: str, story_id: str = "story_01") -> list[dict]:
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end < 0:
        raise ValueError("LLM نے JSON واپس نہیں کیا")
    scenes = json.loads(text[start:end + 1]).get("scenes")
    if not scenes:
        raise ValueError("کوئی سین نہیں ملا")
    windows = []
    for i, s in enumerate(scenes, start=1):
        windows.append({
            "story_id": story_id,
            "scene_id": f"sc_{i:03d}",
            "window_index": i,
            "paragraph_range": [i, i],
            "location": s["location"],
            "characters": s["characters"],
            "dialogue": s["dialogue"],
            "video_prompt": s.get("video_prompt", ""),
            "qa_beats": [],
        })
    return windows


def write_scenes(prompt: str) -> list[dict]:
    key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    if not key:
        raise SystemExit("ANTHROPIC_API_KEY سیٹ نہیں ہے")
    body = {
        "model": os.environ.get("ALINGO_LLM_MODEL", "claude-sonnet-5-6"),
        "max_tokens": 8000,
        "system": SYSTEM,
        "messages": [{"role": "user", "content": prompt}],
    }
    req = urllib.request.Request(
        "https://api.anthropic.com/v1/messages",
        data=json.dumps(body).encode("utf-8"),
        headers={
            "content-type": "application/json",
            "x-api-key": key,
            "anthropic-version": "2023-06-01",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=180) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise SystemExit(f"API خرابی {exc.code}: {exc.read().decode('utf-8', 'replace')}")
    text = "".join(b.get("text", "") for b in data["content"] if b.get("type") == "text")
    return parse_scenes(text)
