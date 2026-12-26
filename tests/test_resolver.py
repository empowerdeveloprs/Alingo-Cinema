import json
from drama_engine.resolver import resolve_reaction

with open("samples/demo_scene.json", encoding="utf-8") as f:
    scene = json.load(f)

with open("character_rigs/sample_character.json", encoding="utf-8") as f:
    char = json.load(f)

result = resolve_reaction(scene, char["state"])
assert result["selected"] == "branch_grace"

high_pride_state = {"pride": 0.95, "trust": 0.2, "empathy": 0.2, "fatigue": 0.8}
result_bitter = resolve_reaction(scene, high_pride_state)
assert result_bitter["selected"] == "branch_bitter"

print("OK:", result["selected"], "|", result_bitter["selected"])
