import io
import sys
import unittest
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import style_from_image  # noqa: E402


class StyleExtractTest(unittest.TestCase):
    def test_extract_palette_and_grain(self):
        img = Image.new("RGB", (64, 64), (198, 120, 92))
        buf = io.BytesIO()
        img.save(buf, "PNG")
        style = style_from_image.extract_style(buf.getvalue(), "test")
        self.assertEqual(set(style["palette"]), {"paper", "ink", "accent", "bg"})
        for value in style["palette"].values():
            self.assertRegex(value, r"^#[0-9a-f]{6}$")
        self.assertGreaterEqual(style["grain"], 0.0)
        self.assertLessEqual(style["grain"], 1.0)
        self.assertGreaterEqual(style["vignette"], 0.0)
        self.assertLessEqual(style["vignette"], 1.0)


if __name__ == "__main__":
    unittest.main()
