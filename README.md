# Alingo Cinema (النگو سینیما)

<p align="center"><img src="assets/Cinema.logo.jpg" alt="Alingo Cinema Logo" width="160" /></p>

Standalone, offline, cloud-free drama and reaction engine for Termux and local Python workflows. It turns structured scenes into deterministic branching dialogue reactions (`branch_grace` vs. `branch_bitter`), synchronized WAV timelines, PNG storyboards, and interactive HTML previews — without real human faces or third-party APIs.

**النگو سینیما** ایک مکمل آف لائن، کلاؤڈ فری ڈرامہ اور ری ایکشن انجن ہے جو کہانی کے مناظر کو برانچنگ مکالموں (`branch_grace` بمقابلہ `branch_bitter`)، آڈیو ٹائم لائن، اسٹوری بورڈ تصاویر اور انٹرایکٹو HTML پری ویو میں بدلتا ہے — بغیر حقیقی چہروں یا بیرونی APIs کے۔

## Project Structure / ڈھانچہ

- `cli.py` — Schema validation, branch overrides, pipeline execution, and `next_character.json` export.
- `drama_engine/` — Deterministic reaction resolver (`pride`, `trust`, `empathy`, `fatigue`).
- `character_rigs/` — Character state definitions (`sample_character.json`).
- `audio_sync/` — Offline WAV timeline builder (`timeline.wav`, `timeline.json`, FFmpeg/wave fallbacks).
- `renderer/` — PNG storyboard generator (`storyboard.png`, segment frames) and HTML preview (`preview.html`).
- `schemas/` & `samples/` — JSON scene schema (`scene_schema.json`) and sample scene (`demo_scene.json`).
- `assets/` — Brand logo (`Cinema.logo.jpg`) and separated UI button assets (`ui_buttons/movie_maker_btn.jpg`).
- `tests/` — Unit tests (`test_resolver.py`).

## Quick Start (Termux) / فوری آغاز

```bash
cd ~/alingo-cinema
python -m unittest discover -s tests
python -m cli --next-character-out output/sc_001/next_character.json

Open output/sc_001/preview.html in a browser (or via local server) to inspect audio sync, segment highlights, and the header logo.
​Branching & State Chaining / برانچنگ اور سین چیننگ
​Deterministic branches: branch_grace and branch_bitter are selected from character state unless overridden via CLI.
​State handoff: Each run can emit next_character.json so downstream scenes inherit updated pride, trust, empathy, and fatigue values.
​Notes / اہم نکات
​Legacy project remains untouched at ~/alingo_video_maker.
​Generated artifacts (output/, output_bitter/, __pycache__/) should stay out of Git via .gitignore.

## ورک فلو اور CLI کمانڈز

[![Alingo Cinema CI](https://github.com/empowerdeveloprs/Alingo-Cinema/actions/workflows/ci.yml/badge.svg?branch=feat/alingo-cinema-v1)](https://github.com/empowerdeveloprs/Alingo-Cinema/actions/workflows/ci.yml)

* **2-پیراگراف سلائیڈنگ ونڈوز (`story_engine.window_builder`):** مکمل کہانی سے `sc_001`، `sc_002` کی ونڈوز، لوکیشن، مکالمے، اور `qa_beats` بناتا ہے۔
* **سنتھیٹک ہیومن ڈائریکٹر (`render_engine.human_director`):** غیر حقیقی/آرٹیفیشل کرداروں کے جاب پے لوڈز (`output/human_render_jobs.json`) تیار اور ریموٹ ڈسپیچ کرتا ہے۔
* **پری ویو سنک (`render_engine.sync_preview`):** جابز کے `video_url` کے مطابق متعلقہ سین کا `preview.html` دوبارہ بناتا ہے۔
* **ملٹی سین ریل (`renderer.multi_preview`):** تمام سینز کے ریموٹ کلپس، لوکیشن، مکالمے، اور `qa_beats` کو `output/cinema_reel.html` میں جمع کرتا ہے۔
* **ریموٹ URL اپ ڈیٹ (`render_engine.set_video_url`):** کسی سین کے لیے `video_url` اور `status` محفوظ کر کے پری ویو و ریل اپ ڈیٹ کرتا ہے۔
* **مکمل رنر (`run_reel.py`):** ونڈوز، جابز، سنک، اور ملٹی سین ریل کو ایک کمانڈ میں چلاتا ہے۔

```bash
python -m story_engine.window_builder
python -m render_engine.human_director
python -m render_engine.sync_preview
python -m renderer.multi_preview
python -m render_engine.set_video_url --scene-id sc_001 --video-url "https://cdn.example.com/alingo-cinema/sc_001.mp4"
python run_reel.py

CI چیک (.github/workflows/ci.yml): ہر push اور PR پر compileall، ونڈو/جاب JSON اسٹرکچر، اور output/cinema_reel.html کی موجودگی کی تصدیق کرتا ہے۔
