from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from PIL import Image

from busby.epaper import PANEL_HEIGHT, PANEL_WIDTH, epaper_url, prepare_image


class EpaperTests(unittest.TestCase):
    def test_epaper_url_preserves_query_and_enables_epaper_mode(self) -> None:
        self.assertEqual(
            epaper_url("http://127.0.0.1:8080/?preview=yes"),
            "http://127.0.0.1:8080/?preview=yes&epaper=1",
        )

    def test_prepare_image_outputs_exact_monochrome_panel_size(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "source.png"
            output = root / "output.png"
            Image.new("RGB", (320, 240), "gray").save(source)

            result = prepare_image(source, output)

            self.assertEqual(result.size, (PANEL_WIDTH, PANEL_HEIGHT))
            self.assertEqual(result.mode, "1")
            self.assertTrue(output.exists())


if __name__ == "__main__":
    unittest.main()
