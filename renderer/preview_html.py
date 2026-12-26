import html
import json
import shutil
from pathlib import Path

LABELS = {
    "line_audio": "مکالمہ (Line)",
    "micro_pause": "خاموش وقفہ (Micro-Pause)",
    "response_audio": "ردِعمل (Response)",
    "tail_pause": "اختتامی ٹیل (Tail Pause)",
}

MOOD_COLORS = {
    "branch_grace": {
        "line_audio": "#2c486c",
        "micro_pause": "#202a3a",
        "response_audio": "#4e7668",
        "tail_pause": "#181e2a",
    },
    "branch_bitter": {
        "line_audio": "#7a3434",
        "micro_pause": "#30161a",
        "response_audio": "#9e422e",
        "tail_pause": "#1c1014",
    },
}


def fmt_ms(ms: int) -> str:
    sec, rem = divmod(max(0, int(ms)), 1000)
    mins, sec = divmod(sec, 60)
    return f"{mins:02d}:{sec:02d}.{rem:03d}"


def build_html_preview(
    manifest_path: Path,
    scene_path: Path,
    out_html: Path,
    logo_path: Path | None = None,
    video_url: str | None = None,
) -> Path:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    scene = json.loads(scene_path.read_text(encoding="utf-8"))

    branch = manifest.get("selected_branch", "branch_grace")
    total_ms = max(1, int(manifest.get("total_duration_ms", 1)))
    segments = manifest.get("segments", [])
    colors = MOOD_COLORS.get(branch, MOOD_COLORS["branch_grace"])

    resolved_video_url = (video_url or manifest.get("video_url") or "").strip()

    branch_data = scene.get("reaction_branches", {}).get(branch, {})
    dialogue_map = {
        "line_audio": scene.get("line", ""),
        "micro_pause": "— خاموشی / احساسات کا ہضم ہونا —",
        "response_audio": branch_data.get("response_line", ""),
        "tail_pause": "— سین کا اختتامی وقفہ —",
    }

    default_logo = Path(__file__).resolve().parent.parent / "assets" / "Cinema.logo.jpg"
    chosen_logo = logo_path if logo_path is not None else default_logo
    logo_html = ""
    if chosen_logo.exists():
        out_assets = out_html.parent / "assets"
        out_assets.mkdir(parents=True, exist_ok=True)
        copied_logo = out_assets / chosen_logo.name
        shutil.copyfile(chosen_logo, copied_logo)
        logo_html = (
            f'<img src="assets/{html.escape(copied_logo.name)}" '
            f'alt="Alingo Cinema Logo" class="brand-logo" />'
        )

    video_html = ""
    if resolved_video_url:
        escaped_video = html.escape(resolved_video_url, quote=True)
        video_html = (
            f'<div class="video-wrap">'
            f'<video id="video" controls playsinline preload="metadata" src="{escaped_video}"></video>'
            f'<div class="video-note">ریموٹ ویڈیو فعال: <code>{html.escape(resolved_video_url)}</code></div>'
            f'</div>'
        )

    cards_html = []
    bar_html = []
    for idx, seg in enumerate(segments):
        kind = seg["kind"]
        start_ms = int(seg["start_ms"])
        end_ms = int(seg["end_ms"])
        dur_ms = int(seg["duration_ms"])
        width_pct = (dur_ms / total_ms) * 100.0
        color = colors.get(kind, "#3b4a5e")
        label = LABELS.get(kind, kind)
        frame_rel = f"frames/frame_{idx:02d}_{kind}.png"
        text = html.escape(dialogue_map.get(kind, ""))

        bar_html.append(
            f'<div class="bar-seg" style="width:{width_pct:.2f}%;background:{color};" '
            f'data-start="{start_ms}" data-end="{end_ms}" title="{html.escape(label)}"></div>'
        )

        cards_html.append(
            f"""
            <article class="card" data-start="{start_ms}" data-end="{end_ms}">
              <img src="{frame_rel}" alt="{html.escape(label)}" class="thumb" />
              <div class="meta">
                <div class="top">
                  <span class="badge" style="background:{color};">{html.escape(label)}</span>
                  <span class="time">{fmt_ms(start_ms)} → {fmt_ms(end_ms)} ({dur_ms}ms)</span>
                </div>
                <p class="dialogue">{text}</p>
              </div>
            </article>
            """
        )

    doc = f"""<!doctype html>
<html lang="ur" dir="rtl">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Alingo Cinema Preview — {html.escape(scene.get("scene_id", "scene"))}</title>
  <link rel="icon" type="image/jpeg" href="assets/Cinema.logo.jpg" />
  <style>
    :root {{
      --bg: #0f131a;
      --panel: #171d27;
      --text: #eef2f7;
      --muted: #98a6ba;
      --accent: #68b5a0;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      padding: 16px;
      font-family: system-ui, -apple-system, sans-serif;
      background: var(--bg);
      color: var(--text);
    }}
    .wrap {{ max-width: 780px; margin: 0 auto; }}
    .brand-header {{
      display: flex;
      align-items: center;
      gap: 12px;
      margin-bottom: 12px;
    }}
    .brand-logo {{
      width: 48px;
      height: 48px;
      object-fit: contain;
      border-radius: 10px;
      background: var(--panel);
      padding: 6px;
      border: 1px solid #242e3d;
      flex-shrink: 0;
    }}
    h1 {{ font-size: 1.2rem; margin: 0 0 4px; }}
    .sub {{ color: var(--muted); font-size: 0.9rem; margin-bottom: 14px; }}
    .player {{
      background: var(--panel);
      border-radius: 12px;
      padding: 14px;
      margin-bottom: 16px;
    }}
    .video-wrap {{ margin-bottom: 12px; }}
    video {{
      width: 100%;
      max-height: 420px;
      border-radius: 10px;
      background: #090c11;
      display: block;
    }}
    .video-note {{
      margin-top: 6px;
      font-size: 0.78rem;
      color: var(--muted);
      direction: ltr;
      text-align: left;
      overflow-wrap: anywhere;
    }}
    audio {{ width: 100%; margin-bottom: 10px; }}
    .mood-bar {{
      display: flex;
      height: 18px;
      border-radius: 9px;
      overflow: hidden;
      background: #0b0e14;
    }}
    .bar-seg {{ height: 100%; transition: opacity 0.15s; opacity: 0.72; }}
    .bar-seg.active {{ opacity: 1; outline: 2px solid #fff; outline-offset: -2px; }}
    .card {{
      display: flex;
      gap: 12px;
      background: var(--panel);
      border: 1px solid #242e3d;
      border-radius: 12px;
      padding: 10px;
      margin-bottom: 10px;
      align-items: center;
      transition: border-color 0.15s, transform 0.15s;
    }}
    .card.active {{
      border-color: var(--accent);
      transform: translateY(-1px);
    }}
    .thumb {{
      width: 112px;
      height: 64px;
      object-fit: cover;
      border-radius: 8px;
      flex-shrink: 0;
      background: #0b0e14;
    }}
    .meta {{ flex: 1; min-width: 0; }}
    .top {{ display: flex; justify-content: space-between; gap: 8px; flex-wrap: wrap; margin-bottom: 6px; }}
    .badge {{ padding: 2px 8px; border-radius: 999px; font-size: 0.75rem; color: #fff; }}
    .time {{ font-family: monospace; font-size: 0.8rem; color: var(--muted); direction: ltr; }}
    .dialogue {{ margin: 0; font-size: 0.95rem; line-height: 1.5; }}
  </style>
</head>
<body>
  <div class="wrap">
    <header class="brand-header">
      {logo_html}
      <div>
        <h1>النگو سینیما — پری ویو ({html.escape(scene.get("scene_id", ""))})</h1>
        <div class="sub" style="margin-bottom:0;">
          برانچ: <strong>{html.escape(branch)}</strong> |
          کل دورانیہ: <strong>{fmt_ms(total_ms)}</strong> |
          کیمرہ موو: <strong>{html.escape(branch_data.get("camera_move", "static"))}</strong>
        </div>
      </div>
    </header>

    <div class="player">
      {video_html}
      <audio id="audio" controls src="timeline.wav"></audio>
      <div class="mood-bar" id="moodBar">
        {"".join(bar_html)}
      </div>
    </div>

    <section id="cards">
      {"".join(cards_html)}
    </section>
  </div>

  <script>
    const audio = document.getElementById("audio");
    const video = document.getElementById("video");
    const items = Array.from(document.querySelectorAll("[data-start][data-end]"));

    function highlightFromSeconds(sec) {{
      const ms = sec * 1000;
      for (const el of items) {{
        const s = Number(el.dataset.start);
        const e = Number(el.dataset.end);
        el.classList.toggle("active", ms >= s && ms < e);
      }}
    }}

    function syncAudioToVideo() {{
      if (!video || !audio) return;
      if (Math.abs(audio.currentTime - video.currentTime) > 0.25) {{
        audio.currentTime = video.currentTime;
      }}
    }}

    if (video) {{
      video.addEventListener("play", () => {{
        syncAudioToVideo();
        audio.muted = true;
        audio.play().catch(() => {{}});
      }});
      video.addEventListener("pause", () => audio.pause());
      video.addEventListener("seeking", syncAudioToVideo);
      video.addEventListener("timeupdate", () => {{
        syncAudioToVideo();
        highlightFromSeconds(video.currentTime);
      }});
    }}

    audio.addEventListener("play", () => {{
      if (video && video.paused) {{
        audio.muted = false;
        video.currentTime = audio.currentTime;
        video.play().catch(() => {{}});
      }}
    }});
    audio.addEventListener("pause", () => {{
      if (video && !video.paused) video.pause();
    }});
    audio.addEventListener("timeupdate", () => {{
      if (!video || video.paused) {{
        audio.muted = false;
        highlightFromSeconds(audio.currentTime);
      }}
    }});
    audio.addEventListener("seeked", () => {{
      if (!video || video.paused) {{
        highlightFromSeconds(audio.currentTime);
      }}
    }});
  </script>
</body>
</html>
"""
    out_html.parent.mkdir(parents=True, exist_ok=True)
    out_html.write_text(doc, encoding="utf-8")
    return out_html
