import json
import runpy
import subprocess
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree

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

    def test_palette_contrast_matrix_uses_swatch_order(self):
        palette = self.query("palette", "241", "--contrast")
        matrix = palette.pop("contrast")
        self.assertEqual(palette, self.query("palette", "241"))
        self.assertEqual([len(row) for row in matrix], [4] * 4)
        self.assertEqual([matrix[i][i] for i in range(4)], [1.0] * 4)
        self.assertEqual(matrix, [list(column) for column in zip(*matrix)])
        self.assertAlmostEqual(matrix[1][2], 2.02752952)
        self.assertAlmostEqual(matrix[1][3], 4.60281275)

    def test_palette_svg_preserves_swatch_labels_and_colors(self):
        for number in ("1", "121", "241"):
            with self.subTest(number=number):
                swatches = self.query("palette", number)["colors"]
                output = subprocess.check_output(
                    [sys.executable, str(SCRIPT), "palette", number, "--svg"]
                )
                svg = ElementTree.fromstring(output)
                self.assertEqual(svg.tag, "{http://www.w3.org/2000/svg}svg")
                self.assertEqual(svg.findtext("{*}title"), f"Palette {number}")
                self.assertEqual([rect.get("fill") for rect in svg.findall("{*}g/{*}rect")],
                                 [swatch["hex"] for swatch in swatches])
                self.assertEqual([label.text for label in svg.findall("{*}g/{*}text")],
                                 [swatch[key] for swatch in swatches for key in ("name", "hex")])

    def test_palette_svg_and_contrast_are_mutually_exclusive(self):
        result = subprocess.run(
            [sys.executable, str(SCRIPT), "palette", "241", "--svg", "--contrast"],
            capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("not allowed with", result.stderr)

    def test_palette_css_reports_contrast_for_the_assigned_pair(self):
        for text, hex_code, ratio, status in (
            ("Dark Medici Blue", "#547076", "4.603", "meets"),
            ("Isabella Color", "#c5a56e", "2.028", "below"),
        ):
            with self.subTest(text=text):
                result = subprocess.run(
                    [sys.executable, str(SCRIPT), "palette", "241", "--css",
                     f"text={text}", "background=#FFEFae", "accent=#dd4027"],
                    capture_output=True, text=True, check=True,
                )
                self.assertEqual(
                    result.stdout,
                    f":root {{\n  --accent: #dd4027;\n  --background: #ffefae;\n"
                    f"  --text: {hex_code};\n}}\n",
                )
                self.assertIn(f"{ratio}:1 ({status} the 4.5:1 threshold", result.stderr)

    def test_palette_css_exports_an_individual_role_without_a_contrast_report(self):
        result = subprocess.run(
            [sys.executable, str(SCRIPT), "palette", "241", "--css", "brand-accent=red orange"],
            capture_output=True, text=True, check=True,
        )
        self.assertEqual(result.stdout, ":root {\n  --brand-accent: #dd4027;\n}\n")
        self.assertEqual(result.stderr, "")

    def test_palette_css_accepts_hex_without_hash_and_sorts_shared_swatch_roles(self):
        result = subprocess.run(
            [
                sys.executable, str(SCRIPT), "palette", "241", "--css",
                "surface=ffefae", "background=FFEFae",
            ],
            capture_output=True, text=True, check=True,
        )
        self.assertEqual(
            result.stdout,
            ":root {\n  --background: #ffefae;\n  --surface: #ffefae;\n}\n",
        )
        self.assertEqual(result.stderr, "")

    def test_palette_css_rejects_invalid_assignments_without_exporting(self):
        for assignments, message in (
            (("accent",), "expected ROLE=SWATCH"),
            (("accent;}=#dd4027",), "expected ROLE=SWATCH"),
            (("accent=#000000",), "swatch for accent is not in this palette"),
            (("accent=#dd4027", "--css", "accent=#ffefae"), "duplicate CSS role: accent"),
        ):
            with self.subTest(assignments=assignments):
                result = subprocess.run(
                    [sys.executable, str(SCRIPT), "palette", "241", "--css", *assignments],
                    capture_output=True, text=True,
                )
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")
                self.assertIn(message, result.stderr)

    def test_search_by_name_hex_and_book(self):
        variants = self.query("colors", "eugenia red")
        self.assertEqual([color["name"] for color in variants],
                         ["Eugenia Red | A", "Eugenia Red | B"])
        self.assertEqual(self.query("colors", "--book", "a", "#DA525D"), variants[1:])
        self.assertEqual(self.query("colors", "--book", "a", "da525d"), variants[1:])
        self.assertEqual(self.query("colors", "--book", "B", "#DA525D"), [])
        self.assertEqual(self.query("colors", "Dull Violet Black")[0]["cmyk"], [95, 106, 38, 50])

    def test_find_requires_all_exact_swatches(self):
        found = self.query("find", "--size", "3", "cerulian blue", "#F9C1CE")
        self.assertEqual(found, [self.query("palette", "227")])
        self.assertEqual(self.query("find", "--size", "3", "cerulian blue", "f9c1ce"), found)
        self.assertEqual(self.query("find", "--size", "2", "Cerulian Blue", "#f9c1ce"), [])
        self.assertEqual(self.query("find", "Red Orange", "#dd4027"), [])
        self.assertEqual(self.query("find", "Cerulian"), [])

    def test_find_returns_curated_palettes_in_catalog_order(self):
        path = SCRIPT.parent.parent / "references" / "palette-tags.json"
        tags = json.loads(path.read_text(encoding="utf-8"))
        palettes = {str(palette["number"]): palette for palette in self.query("find")}
        self.assertLessEqual(tags.keys(), palettes.keys())
        for tag in ("botanical", "earthy", "industrial"):
            with self.subTest(tag=tag):
                expected = [
                    palette for number, palette in palettes.items()
                    if tag in tags.get(number, [])
                ]
                self.assertTrue(expected)
                self.assertEqual(self.query("find", "--tag", tag), expected)

    def test_find_combines_case_insensitive_tag_with_other_filters(self):
        found = self.query(
            "find", "--tag", "INDUSTRIAL", "--size", "3", "--min-contrast", "9.5", "Neutral Gray"
        )
        self.assertEqual([palette["number"] for palette in found], [139, 221])
        self.assertEqual(self.query("find", "--tag", "industrial", "--min-contrast", "21"), [])

    def test_find_lists_available_tags_on_invalid_tag(self):
        result = subprocess.run([sys.executable, str(SCRIPT), "find", "--tag", "unknown"],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)
        self.assertIn(
            "unknown palette tag 'unknown'. Available tags: botanical, earthy, industrial",
            result.stderr,
        )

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

    def test_ciede2000_reference_pairs(self):
        distance = runpy.run_path(str(SCRIPT))["ciede2000"]
        # Reference pairs 1, 7, and 10–11 from Sharma, Wu, and Dalal (2005).
        for first, second, expected in (
            ((50, 2.6772, -79.7751), (50, 0, -82.7485), 2.0425),
            ((50, 0, 0), (50, -1, 2), 2.3669),
            ((50, 2.49, -0.001), (50, -2.49, 0.001), 7.1792),
            ((50, 2.49, -0.001), (50, -2.49, 0.0011), 7.2195),
        ):
            with self.subTest(first=first, second=second):
                self.assertAlmostEqual(distance(first, second), expected, delta=0.00005)
                self.assertAlmostEqual(distance(second, first), expected, delta=0.00005)

    def test_colors_near_accepts_either_metric(self):
        args = ("colors", "--near", "#2563eb", "--limit", "1")
        [default] = self.query(*args)
        self.assertEqual(self.query(*args, "--metric", "cie76"), [default])
        [closest] = self.query(*args, "--metric", "ciede2000")
        self.assertEqual((closest["name"], closest["distance"]), ("Blue", 8.59))
        self.assertNotEqual(closest["distance"], default["distance"])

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

    def test_rank_matches_seed_order_without_reordering_swatches(self):
        [match] = self.query(
            "rank", "547076", "#DD4027", "#ffefae", "--size", "4",
            "--min-contrast", "4.5", "--metric", "ciede2000", "--limit", "1",
        )
        self.assertEqual(match, {
            **self.query("palette", "241"),
            "distance": 0,
            "assignments": [
                {"seed": "#547076", "swatch_index": 3, "distance": 0},
                {"seed": "#dd4027", "swatch_index": 0, "distance": 0},
                {"seed": "#ffefae", "swatch_index": 1, "distance": 0},
            ],
        })
        self.assertEqual(self.query("rank", "547076", "--min-contrast", "21"), [])

    def test_rank_uses_distinct_swatches_and_breaks_ties_by_palette_number(self):
        [match] = self.query("rank", "dd4027", "dd4027", "--limit", "1")
        self.assertGreater(match["distance"], 0)
        self.assertEqual(len({item["swatch_index"] for item in match["assignments"]}), 2)
        ranked = self.query("rank", "dd4027", "--limit", "3")
        self.assertEqual([p["distance"] for p in ranked], [0, 0, 0])
        self.assertEqual([p["number"] for p in ranked], sorted(p["number"] for p in ranked))

    def test_rank_and_metric_reject_invalid_arguments(self):
        for args, message in (
            (("rank", "bad"), "invalid hex color"),
            (("rank", *["dd4027"] * 5), "at most four"),
            (("rank", *["dd4027"] * 3, "--size", "2"), "--size must be at least"),
            (("colors", "--metric", "cie76"), "--metric requires --near"),
        ):
            with self.subTest(args=args):
                result = subprocess.run(
                    [sys.executable, str(SCRIPT), *args], capture_output=True, text=True
                )
                self.assertEqual(result.returncode, 2)
                self.assertIn(message, result.stderr)


if __name__ == "__main__":
    unittest.main()
