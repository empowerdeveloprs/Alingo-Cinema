from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any


def split_paragraphs(story_text: str) -> list[str]:
    parts = [p.strip() for p in re.split(r"\n\s*\n+", story_text.strip()) if p.strip()]
    return parts


def infer_location(window_text: str, index: int) -> dict[str, str]:
    lower = window_text.lower()
    if any(k in lower for k in ["بارش", "صحن", "rain", "courtyard"]):
        return {"name": "بارش بھیگا صحن", "time_of_day": "night", "mood": "tense_quiet"}
    if any(k in lower for k in ["کمرہ", "دالان", "room", "hall"]):
        return {"name": "اندھیرا دالان", "time_of_day": "evening", "mood": "reflective"}
    return {"name": f"منظر گاہ {index:02d}", "time_of_day": "dusk", "mood": "dramatic"}


def build_sliding_windows(
    story_text: str,
    story_id: str = "story_01",
    window_size: int = 2,
    characters: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    paragraphs = split_paragraphs(story_text)
    if not paragraphs:
        return []

    roster = characters or [
        {"id": "art_zain", "archetype": "artificial_actor", "outfit_id": "coat_dark", "expression": "guarded"},
        {"id": "art_sara", "archetype": "artificial_actor", "outfit_id": "shawl_slate", "expression": "composed"},
    ]

    if len(paragraphs) < window_size:
        pairs = [(0, len(paragraphs) - 1, paragraphs)]
    else:
        pairs = [
            (i, i + window_size - 1, paragraphs[i : i + window_size])
            for i in range(len(paragraphs) - window_size + 1)
        ]

    windows: list[dict[str, Any]] = []
    for idx, (start_i, end_i, chunk) in enumerate(pairs, start=1):
        combined = "\n\n".join(chunk)
        prev_hook = paragraphs[start_i - 1][:120] if start_i > 0 else ""
        next_hook = paragraphs[end_i + 1][:120] if end_i + 1 < len(paragraphs) else ""

        windows.append(
            {
                "story_id": story_id,
                "scene_id": f"sc_{idx:03d}",
                "window_index": idx,
                "paragraph_range": [start_i + 1, end_i + 1],
                "prev_context_summary": prev_hook,
                "next_hook": next_hook,
                "location": infer_location(combined, idx),
                "characters": roster,
                "dialogue": [
                    {
                        "speaker": roster[0]["id"],
                        "line": f"پیراگراف {start_i + 1} سے {end_i + 1} کے تناظر میں بات واضح ہے: کیا ہم سچ کا سامنا کریں گے؟",
                    },
                    {
                        "speaker": roster[1 % len(roster)]["id"],
                        "line": "ہر لفظ کا وزن پچھلے اور اگلے منظر سے جڑا ہے۔",
                    },
                ],
                "qa_beats": [
                    {
                        "question": f"پیراگراف {start_i + 1} اور {end_i + 1} کے درمیان اصل کشمکش کیا ہے؟",
                        "answer_grace": "اعتماد بحال کرنے کے لیے حقیقت کو نرمی سے تسلیم کرنا۔",
                        "answer_bitter": "ماضی کے فیصلوں کا بوجھ اب مزید نہیں اٹھایا جا سکتا۔",
                    }
                ],
                "source_paragraphs": chunk,
            }
        )

    return windows


def main() -> None:
    sample_story = (
        "رات کی بارش میں زین پرانے خط کے ساتھ صحن میں کھڑا رہا۔\n\n"
        "سارا دروازے پر آئی تو اس کی آنکھوں میں سوال تھا مگر لہجہ ٹھہرا ہوا تھا۔\n\n"
        "صبح کی روشنی میں دونوں نے فیصلہ کیا کہ ادھوری بات ختم ہونی چاہیے۔"
    )
    out = build_sliding_windows(sample_story)
    out_path = Path("output/story_windows.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Generated {len(out)} windows -> {out_path}")


if __name__ == "__main__":
    main()
