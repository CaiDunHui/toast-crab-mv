import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import storyboard  # noqa: E402


class StoryboardTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = json.loads((ROOT / "config" / "config.example.json").read_text(encoding="utf-8"))

    def test_sample_lyrics_not_empty(self):
        path = ROOT / "samples" / "lyrics.example.srt"
        self.assertGreater(path.stat().st_size, 0)
        cues = storyboard.parse_srt(path)
        self.assertEqual(len(cues), 4)
        self.assertEqual(cues[0]["text"], "第一句示例歌词")

    def test_parse_lrc(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "a.lrc"
            p.write_text("[00:01.00]第一句\n[00:03.50]第二句\n", encoding="utf-8")
            cues = storyboard.parse_lrc(p)
            self.assertEqual(len(cues), 2)
            self.assertAlmostEqual(cues[0]["start"], 1.0)
            self.assertGreater(cues[0]["end"], cues[0]["start"])

    def test_audio_only_storyboard(self):
        audio = storyboard.AudioMap({
            "duration": 12.0,
            "beat_times_sec": [i * 0.5 for i in range(24)],
            "proposed_section_starts": [4.0, 8.0],
            "drop_candidates": [4.0],
            "energy_curve_2s": [[0, -30, -20], [2, -24, -15], [4, -12, -8],
                                [6, -14, -9], [8, -10, -7], [10, -20, -12]],
        }, 12.0)
        frames, bounds, lyrics = storyboard.audio_only_storyboard(self.cfg, 12.0, audio)
        self.assertTrue(frames)
        self.assertEqual(lyrics, [])
        self.assertEqual(frames[-1]["end"], 12.0)
        allowed = set(storyboard.SCENE_FLAGS) | set(storyboard.scene_packs_payload(self.cfg))
        for f in frames:
            self.assertEqual(f.get("lyric"), "")
            self.assertIn(f["set"], allowed)

    def test_sample_storyboard(self):
        frames, bounds = storyboard.load_manual(ROOT / "samples" / "storyboard.example.json")
        self.assertTrue(frames)
        self.assertTrue(bounds)

    def test_character_and_scene_payloads(self):
        chars, default, mapping = storyboard.character_packs_payload(self.cfg)
        self.assertIn(default, chars)
        self.assertTrue(chars)
        scenes = storyboard.scene_packs_payload(self.cfg)
        self.assertIn("seaside-diorama", scenes)


if __name__ == "__main__":
    unittest.main()
