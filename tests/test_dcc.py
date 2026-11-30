import json
import subprocess
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "skills" / "dcc" / "scripts" / "dcc.py"


class DccTests(unittest.TestCase):
    def query(self, *args):
        with tempfile.TemporaryDirectory() as directory:
            output = subprocess.check_output([sys.executable, str(SCRIPT), *args], cwd=directory)
        return json.loads(output)

    def test_catalog(self):
        colors = self.query("colors")
        self.assertEqual(len({color["name"] for color in colors}), 159)
        self.assertEqual(Counter(color["book"] for color in colors),
                         dict(zip("ABCDEF", (38, 49, 23, 23, 20, 6))))
        for color in colors:
            self.assertEqual(color["hex"], "#" + bytes(color["rgb"]).hex())

        palettes = self.query("find")
        self.assertEqual([palette["number"] for palette in palettes], list(range(1, 349)))
        self.assertEqual([len(palette["colors"]) for palette in palettes],
                         [2] * 120 + [3] * 120 + [4] * 108)
        for palette in palettes:
            number = palette["number"]
            expected = [
                {"name": color["name"], "hex": color["hex"]}
                for color in colors
                if number in color["combinations"]
            ]
            self.assertEqual(palette["colors"], expected)

    def test_palette_preserves_swatch_order(self):
        self.assertEqual(
            self.query("palette", "241"),
            {
                "number": 241,
                "colors": [
                    {"name": "Red Orange", "hex": "#dd4027"},
                    {"name": "Pale Lemon Yellow", "hex": "#ffefae"},
                    {"name": "Isabella Color", "hex": "#c5a56e"},
                    {"name": "Dark Medici Blue", "hex": "#547076"},
                ],
            },
        )

    def test_search_by_name_hex_and_book(self):
        variants = self.query("colors", "eugenia red")
        self.assertEqual([color["name"] for color in variants],
                         ["Eugenia Red | A", "Eugenia Red | B"])
        self.assertEqual(self.query("colors", "--book", "a", "#DA525D"), variants[1:])
        self.assertEqual(self.query("colors", "--book", "B", "#DA525D"), [])
        self.assertEqual(self.query("colors", "Dull Violet Black")[0]["cmyk"], [95, 106, 38, 50])

    def test_find_requires_all_exact_swatches(self):
        found = self.query("find", "--size", "3", "cerulian blue", "#F9C1CE")
        self.assertEqual(found, [self.query("palette", "227")])
        self.assertEqual(self.query("find", "--size", "2", "Cerulian Blue", "#f9c1ce"), [])
        self.assertEqual(self.query("find", "Cerulian"), [])

    def test_unknown_palette_number(self):
        result = subprocess.run([sys.executable, str(SCRIPT), "palette", "349"],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)
        self.assertIn("unknown palette number: 349", result.stderr)

    def test_colors_near_and_limit(self):
        nearest = self.query("colors", "--near", "2563eb", "--limit", "3")
        self.assertEqual(len(nearest), 3)
        distances = [item["distance"] for item in nearest]
        self.assertEqual(distances, sorted(distances))

        bad_limit = subprocess.run([sys.executable, str(SCRIPT), "colors", "--limit", "0"],
                                   capture_output=True, text=True)
        self.assertEqual(bad_limit.returncode, 2)

    def test_colors_near_exact_screen_colors(self):
        for hex_code, name in (
            ("#0093a5", "Cerulian Blue"),
            ("#00978d", "Benzol Green"),
            ("#00939b", "Peacock Blue"),
        ):
            with self.subTest(hex_code=hex_code):
                [exact] = self.query("colors", "--near", hex_code, "--limit", "1")
                self.assertEqual(exact["name"], name)
                self.assertEqual(exact["distance"], 0)

    def test_colors_near_sorts_before_rounding(self):
        nearest = self.query("colors", "--near", "#00008d", "--limit", "2")
        self.assertEqual([color["name"] for color in nearest], ["Red Violet", "Blue Violet"])
        self.assertEqual([color["distance"] for color in nearest], [44.81, 44.81])

    def test_colors_near_rejects_invalid_hex(self):
        for hex_code in ("not-a-hex", "##00ff00", "#-1ff00", "#a 0000"):
            with self.subTest(hex_code=hex_code):
                result = subprocess.run(
                    [sys.executable, str(SCRIPT), "colors", "--near", hex_code],
                    capture_output=True, text=True,
                )
                self.assertEqual(result.returncode, 2)
                self.assertIn("invalid hex color", result.stderr)

    def test_find_min_contrast(self):
        self.assertEqual(len(self.query("find", "--min-contrast", "1")), 348)
        self.assertEqual(len(self.query("find", "--min-contrast", "4.5")), 135)
        self.assertEqual(len(self.query("find", "--min-contrast", "7.0")), 60)
        self.assertEqual(self.query("find", "--min-contrast", "21"), [])

        filtered = self.query("find", "--size", "3", "--min-contrast", "4.5", "Cerulian Blue")
        self.assertGreater(len(filtered), 0)
        for palette in filtered:
            self.assertEqual(len(palette["colors"]), 3)
            self.assertTrue(any(c["name"] == "Cerulian Blue" for c in palette["colors"]))

    def test_find_rejects_invalid_min_contrast(self):
        for ratio in ("NaN", "inf", "-inf", "0.99", "21.01"):
            with self.subTest(ratio=ratio):
                result = subprocess.run(
                    [sys.executable, str(SCRIPT), "find", f"--min-contrast={ratio}"],
                    capture_output=True, text=True,
                )
                self.assertEqual(result.returncode, 2)
                self.assertIn("--min-contrast", result.stderr)


if __name__ == "__main__":
    unittest.main()
