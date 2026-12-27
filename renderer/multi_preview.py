from __future__ import annotations

import html
import json
import shutil
from pathlib import Path


def build_multi_scene_reel(
    jobs_path: Path = Path("output/human_render_jobs.json"),
    windows_path: Path = Path("output/story_windows.json"),
    out_html: Path = Path("output/cinema_reel.html"),
    logo_path: Path | None = None,
) -> Path:
    jobs = json.loads(jobs_path.read_text(encoding="utf-8")) if jobs_path.exists() else []
    windows = json.loads(windows_path.read_text(encoding="utf-8")) if windows_path.exists() else []
    window_map = {w.get("scene_id"): w for w in windows}

    default_logo = Path(__file__).resolve().parent.parent / "assets" / "Cinema.logo.jpg"
    chosen_logo = logo_path if logo_path is not None else default_logo
    logo_html = ""
    if chosen_logo.exists():
        out_assets = out_html.parent / "assets"
        out_assets.mkdir(parents=True, exist_ok=True)
        copied = out_assets / chosen_logo.name
        shutil.copyfile(chosen_logo, copied)
        logo_html = (
            f'<img src="assets/{html.escape(copied.name)}" '
            f'alt="Alingo Cinema Logo" class="brand-logo" />'
        )

    clips = []
    for idx, job in enumerate(jobs):
        scene_id = job.get("scene_id", f"sc_{idx + 1:03d}")
        win = window_map.get(scene_id, {})
        loc = job.get("camera", {}).get("location") or win.get("location", {})
        clips.append(
            {
                "scene_id": scene_id,
                "branch": job.get("branch", "branch_grace"),
                "status": job.get("status", "queued_offline_payload"),
                "video_url": job.get("video_url") or "",
                "audio_src": f"{scene_id}/timeline.wav",
                "location_name": loc.get("name", scene_id),
                "time_of_day": loc.get("time_of_day", "dusk"),
                "mood": loc.get("mood", "dramatic"),
                "paragraph_range": job.get("paragraph_range", win.get("paragraph_range", [])),
                "dialogue": job.get("dialogue") or win.get("dialogue", []),
                "qa_beats": job.get("qa_beats") or win.get("qa_beats", []),
            }
        )

    def safe(v):
        if isinstance(v, str):
            return html.escape(v, quote=False)
        if isinstance(v, list):
            return [safe(x) for x in v]
        if isinstance(v, dict):
            return {k: safe(x) for k, x in v.items()}
        return v

    clips = [{k: (v if k in ("video_url", "audio_src") else safe(v)) for k, v in c.items()} for c in clips]
    clips_json = json.dumps(clips, ensure_ascii=False).replace("</", "<\\/")

    doc = f"""<!doctype html>
<html lang="ur" dir="rtl">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Alingo Cinema — Multi-Scene Reel</title>
  <link rel="icon" type="image/jpeg" href="assets/Cinema.logo.jpg" />
  <style>
    :root {{
      --bg: #0f131a;
      --panel: #171d27;
      --text: #eef2f7;
      --muted: #98a6ba;
      --accent: #68b5a0;
      --border: #242e3d;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      padding: 16px;
      font-family: system-ui, -apple-system, sans-serif;
      background: var(--bg);
      color: var(--text);
    }}
    .wrap {{ max-width: 820px; margin: 0 auto; }}
    .brand {{ display: flex; align-items: center; gap: 12px; margin-bottom: 14px; }}
    .brand-logo {{
      width: 48px; height: 48px; border-radius: 10px; object-fit: contain;
      background: var(--panel); border: 1px solid var(--border); padding: 6px;
    }}
    .tabs {{ display: flex; gap: 8px; flex-wrap: wrap; margin-bottom: 14px; }}
    .tab {{
      border: 1px solid var(--border); background: var(--panel); color: var(--text);
      padding: 8px 14px; border-radius: 999px; cursor: pointer; font-size: 0.9rem;
    }}
    .tab.active {{ background: var(--accent); color: #091116; border-color: var(--accent); font-weight: 700; }}
    .stage {{
      background: var(--panel); border: 1px solid var(--border);
      border-radius: 14px; padding: 14px; margin-bottom: 14px;
    }}
    video {{ width: 100%; max-height: 430px; border-radius: 10px; background: #090c11; display: none; }}
    video.ready {{ display: block; }}
    audio {{ width: 100%; margin-top: 10px; }}
    .meta-row {{ display: flex; flex-wrap: wrap; gap: 8px; margin-top: 10px; color: var(--muted); font-size: 0.88rem; }}
    .pill {{ background: #0e131b; border: 1px solid var(--border); border-radius: 999px; padding: 4px 10px; }}
    .box {{
      background: var(--panel); border: 1px solid var(--border);
      border-radius: 12px; padding: 12px; margin-bottom: 12px;
    }}
    .box h3 {{ margin: 0 0 8px; font-size: 1rem; color: var(--accent); }}
    .line {{ margin: 6px 0; line-height: 1.6; }}
    .qa-q {{ font-weight: 700; margin-bottom: 6px; }}
    .qa-a {{ color: var(--muted); margin: 4px 0; font-size: 0.92rem; }}
  </style>
</head>
<body>
  <div class="wrap">
    <header class="brand">
      {logo_html}
      <div>
        <h1 style="margin:0;font-size:1.2rem;">النگو سینیما — ملٹی سین ریل</h1>
        <div style="color:var(--muted);font-size:0.88rem;">ریموٹ کلپس، لوکیشن، مکالمے اور سوال/جواب سوئچر</div>
      </div>
    </header>

    <nav class="tabs" id="tabs"></nav>

    <section class="stage">
      <video id="reelVideo" controls playsinline preload="metadata"></video>
      <div id="videoFallback" style="color:var(--muted);font-size:0.9rem;padding:12px 0;">
        اس سین کے لیے ابھی ریموٹ <code>video_url</code> موجود نہیں؛ لوکل آڈیو ٹائم لائن فعال ہے۔
      </div>
      <audio id="reelAudio" controls></audio>
      <div class="meta-row" id="metaRow"></div>
    </section>

    <section class="box">
      <h3>مکالمات</h3>
      <div id="dialogueList"></div>
    </section>

    <section class="box">
      <h3>سوال و جواب (QA Beats)</h3>
      <div id="qaList"></div>
    </section>
  </div>

  <script>
    const clips = {clips_json};
    const tabsEl = document.getElementById("tabs");
    const videoEl = document.getElementById("reelVideo");
    const fallbackEl = document.getElementById("videoFallback");
    const audioEl = document.getElementById("reelAudio");
    const metaEl = document.getElementById("metaRow");
    const dialogueEl = document.getElementById("dialogueList");
    const qaEl = document.getElementById("qaList");
    let currentIdx = 0;

    function renderClip(index) {{
      if (!clips.length) return;
      currentIdx = index;
      const clip = clips[index];

      Array.from(tabsEl.children).forEach((btn, i) => {{
        btn.classList.toggle("active", i === index);
      }});

      if (clip.video_url) {{
        videoEl.src = clip.video_url;
        videoEl.classList.add("ready");
        fallbackEl.style.display = "none";
      }} else {{
        videoEl.pause();
        videoEl.removeAttribute("src");
        videoEl.classList.remove("ready");
        fallbackEl.style.display = "block";
      }}

      audioEl.src = clip.audio_src;

      const rangeText = Array.isArray(clip.paragraph_range) && clip.paragraph_range.length === 2
        ? `پیراگراف ${{clip.paragraph_range[0]}}–${{clip.paragraph_range[1]}}`
        : "";

      metaEl.innerHTML = [
        `<span class="pill">سین: ${{clip.scene_id}}</span>`,
        `<span class="pill">لوکیشن: ${{clip.location_name}}</span>`,
        `<span class="pill">وقت/موڈ: ${{clip.time_of_day}} / ${{clip.mood}}</span>`,
        `<span class="pill">اسٹیٹس: ${{clip.status}}</span>`,
        rangeText ? `<span class="pill">${{rangeText}}</span>` : "",
      ].join("");

      dialogueEl.innerHTML = (clip.dialogue || []).map(d =>
        `<p class="line"><strong>${{d.speaker}}:</strong> ${{d.line}}</p>`
      ).join("") || `<p class="line" style="color:var(--muted);">مکالمہ درج نہیں۔</p>`;

      qaEl.innerHTML = (clip.qa_beats || []).map(q => `
        <div style="margin-bottom:10px;">
          <div class="qa-q">سوال: ${{q.question}}</div>
          <div class="qa-a">نرم جواب: ${{q.answer_grace || ""}}</div>
          <div class="qa-a">سخت جواب: ${{q.answer_bitter || ""}}</div>
        </div>
      `).join("") || `<p class="line" style="color:var(--muted);">سوال/جواب موجود نہیں۔</p>`;
    }}

    clips.forEach((clip, i) => {{
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "tab";
      btn.textContent = `${{clip.scene_id}} · ${{clip.location_name}}`;
      btn.addEventListener("click", () => renderClip(i));
      tabsEl.appendChild(btn);
    }});

    renderClip(0);
  </script>
</body>
</html>
"""
    out_html.parent.mkdir(parents=True, exist_ok=True)
    out_html.write_text(doc, encoding="utf-8")
    return out_html


def main() -> None:
    out = build_multi_scene_reel()
    print("Built multi-scene reel:", out)


if __name__ == "__main__":
    main()
