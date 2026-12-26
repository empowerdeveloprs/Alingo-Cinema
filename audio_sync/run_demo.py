import json
from pathlib import Path
from drama_engine.resolver import resolve_reaction
from audio_sync.timeline import build_timeline, render_timeline_wav, export_manifest

scene = json.loads(Path("samples/demo_scene.json").read_text(encoding="utf-8"))
char = json.loads(Path("character_rigs/sample_character.json").read_text(encoding="utf-8"))

resolved = resolve_reaction(scene, char["state"])
segments = build_timeline(scene, resolved)

out_dir = Path("output/sc_001")
wav_path = render_timeline_wav(segments, out_dir / "timeline.wav")
export_manifest(segments, resolved["selected"], out_dir / "timeline.json")

print("Branch:", resolved["selected"])
print("WAV:", wav_path)
print("Manifest:", out_dir / "timeline.json")
