import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import lyrics_semantics  # noqa: E402


class LyricsSemanticsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = json.loads((ROOT / "config" / "config.example.json").read_text(encoding="utf-8"))

    def analyze(self, text, cfg=None):
        return lyrics_semantics.analyze(text, cfg or self.cfg, {})

    def test_scene_follows_lyric(self):
        r = self.analyze("她站在海边")
        self.assertEqual(r["scene"], "seaside-diorama")
        self.assertEqual(r["expr"], "neutral")

    def test_weather_mood(self):
        r = self.analyze("晚霞落在她脸上")
        self.assertEqual(r["scene"], "seaside-diorama")
        self.assertEqual(r["expr"], "happy")

    def test_fireworks_is_not_holding_flower(self):
        r = self.analyze("他站在烟花下")
        self.assertEqual(r["scene"], "ferris-wheel")
        self.assertEqual(r["expr"], "surprised")
        self.assertEqual(r["action"], "idle")
        self.assertFalse(r["prop"])

    def test_heartbeat_is_not_jump(self):
        r = self.analyze("爱像心跳一样")
        self.assertEqual(r["scene"], "heart-room")
        self.assertEqual(r["action"], "idle")

    def test_negation(self):
        r = self.analyze("不开心的时候")
        self.assertEqual(r["expr"], "sad")
        self.assertNotEqual(r["scene"], "heart-room")

    def test_no_longer_laughing(self):
        r = self.analyze("不再笑了")
        self.assertEqual(r["expr"], "sad")

    def test_walk_and_city(self):
        r = self.analyze("走在城市街头")
        self.assertEqual(r["scene"], "city-street")
        self.assertEqual(r["action"], "walk")

    def test_photo_action_and_prop(self):
        r = self.analyze("把照片一张张拼好")
        self.assertEqual(r["scene"], "wall")
        self.assertEqual(r["action"], "hold")
        self.assertEqual(r["prop"], "photo")

    def test_hug_and_cry(self):
        r = self.analyze("抱着你哭")
        self.assertEqual(r["action"], "hug")
        self.assertEqual(r["expr"], "sad")

    def test_custom_semantics_override(self):
        cfg = copy.deepcopy(self.cfg)
        cfg["semantics"] = {
            "scene": {"天台": "city-street"},
            "expression": {"释然": "happy"},
            "action": {"转圈": "jump"},
        }
        r = self.analyze("天台上转圈，释然", cfg)
        self.assertEqual(r["scene"], "city-street")
        self.assertEqual(r["expr"], "happy")
        self.assertEqual(r["action"], "jump")


if __name__ == "__main__":
    unittest.main()
