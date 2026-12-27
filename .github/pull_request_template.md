## خلاصہ
<!-- مختصراً بتائیں کہ اس PR میں کیا بدلا ہے -->

## ٹیسٹ چیک لسٹ
- [ ] `python -m story_engine.window_builder` سے `sc_001` اور `sc_002` کی 2-پیراگراف ونڈوز درست بنیں
- [ ] `output/human_render_jobs.json` میں `identity_mode: synthetic_non_real` اور فال بیک اسٹیٹس موجود ہے
- [ ] `python run_reel.py` سے ہر سین کے لیے `timeline.wav` اور `timeline.json` خودکار بنے
- [ ] `output/sc_001/preview.html` میں `<video>` سنک، آڈیو، اور `assets/Cinema.logo.jpg` درست لوڈ ہوئے
- [ ] `output/cinema_reel.html` میں ملٹی سین سوئچر، لوکیشن، مکالمے، اور `qa_beats` درست دکھ رہے ہیں
- [ ] `python -m render_engine.set_video_url` سے ریموٹ `video_url` اپ ڈیٹ ہو کر پری ویو تازہ ہوا
- [ ] `git remote -v` پر `Alingo-Cinema.git` درست ہے اور `.gitignore` کے مطابق ورکنگ ٹری صاف ہے
