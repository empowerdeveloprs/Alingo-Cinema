import json
import unittest

from drama_engine.resolver import resolve_reaction
from story_engine.llm_writer import parse_scenes


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


class Tests(unittest.TestCase):
    def test_branches(self):
        scene = load("samples/demo_scene.json")
        calm = load("character_rigs/sample_character.json")["state"]
        angry = {"pride": 0.95, "trust": 0.2, "empathy": 0.2, "fatigue": 0.8}
        self.assertEqual(resolve_reaction(scene, calm)["selected"], "branch_grace")
        self.assertEqual(resolve_reaction(scene, angry)["selected"], "branch_bitter")

    def test_parse_scenes(self):
        fake = '```json\n{"scenes":[{"location":{"name":"Tokyo"},"characters":[],"dialogue":[]}]}\n```'
        self.assertEqual(parse_scenes(fake)[0]["scene_id"], "sc_001")


if __name__ == "__main__":
    unittest.main()
