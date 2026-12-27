from __future__ import annotations


def read_script(text: str, story_id: str = "story_01") -> list[dict]:
    scenes: list[dict] = []
    for number, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        head, sep, rest = line.partition(":")
        head, rest = head.strip(), rest.strip()
        if not sep or not rest:
            raise SystemExit(f"لائن {number} میں 'نام: متن' نہیں ہے: {line}")
        if head == "منظر":
            parts = [p.strip() for p in rest.split("|")] + ["", ""]
            i = len(scenes) + 1
            scenes.append({
                "story_id": story_id,
                "scene_id": f"sc_{i:03d}",
                "window_index": i,
                "paragraph_range": [i, i],
                "location": {"name": parts[0], "time_of_day": parts[1] or "day", "mood": parts[2] or "dramatic"},
                "characters": [],
                "dialogue": [],
                "video_prompt": "",
                "qa_beats": [],
            })
        elif not scenes:
            raise SystemExit("اسکرپٹ 'منظر:' سے شروع کریں")
        elif head == "ویڈیو":
            scenes[-1]["video_prompt"] = rest
        else:
            if head not in [c["id"] for c in scenes[-1]["characters"]]:
                scenes[-1]["characters"].append({"id": head})
            scenes[-1]["dialogue"].append({"speaker": head, "line": rest})
    if not scenes:
        raise SystemExit("اسکرپٹ خالی ہے")
    return scenes
