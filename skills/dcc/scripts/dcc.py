"""Query the bundled Sanzo Wada palette catalog."""

import argparse
import json
import math
import re
from pathlib import Path

CATALOG = Path(__file__).resolve().parents[1] / "references" / "colors.json"
BOOKS = "ABCDEF"


def parse_hex(value):
    """Parse a #RRGGBB or RRGGBB hex string into an (r, g, b) tuple."""
    text = value.strip().removeprefix("#")
    if re.fullmatch(r"[0-9a-fA-F]{6}", text) is None:
        raise ValueError(f"invalid hex color: {value}")
    return tuple(bytes.fromhex(text))


def srgb_to_lab(rgb):
    """Convert an 8-bit sRGB tuple to CIE Lab using a D50 illuminant."""
    r, g, b = (
        (c / 255.0) / 12.92
        if (c / 255.0) <= 0.04045
        else ((c / 255.0 + 0.055) / 1.055) ** 2.4
        for c in rgb
    )
    x = 0.4360747 * r + 0.3850649 * g + 0.1430804 * b
    y = 0.2225045 * r + 0.7168786 * g + 0.0606169 * b
    z = 0.0139322 * r + 0.0971045 * g + 0.7141733 * b
    cutoff = (6 / 29) ** 3
    fx, fy, fz = (
        t ** (1 / 3) if t > cutoff else (t / (3 * (6 / 29) ** 2)) + 4 / 29
        for t in (x / 0.96422, y / 1.0, z / 0.82521)
    )
    return [116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)]


def relative_luminance(rgb):
    """Return WCAG 2.1 relative luminance for an 8-bit sRGB tuple."""
    r, g, b = (
        (c / 255.0) / 12.92
        if (c / 255.0) <= 0.04045
        else ((c / 255.0 + 0.055) / 1.055) ** 2.4
        for c in rgb
    )
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(rgb_a, rgb_b):
    """Return WCAG contrast ratio between two 8-bit sRGB tuples."""
    lum_a = relative_luminance(rgb_a)
    lum_b = relative_luminance(rgb_b)
    lighter, darker = max(lum_a, lum_b), min(lum_a, lum_b)
    return (lighter + 0.05) / (darker + 0.05)


def max_contrast(rgbs):
    """Return the maximum pairwise WCAG contrast ratio in a list of RGBs."""
    return max(
        (
            contrast_ratio(rgbs[i], rgbs[j])
            for i in range(len(rgbs))
            for j in range(i + 1, len(rgbs))
        ),
        default=1.0,
    )


def matches(color, query, *, partial_name=False):
    if query.startswith("#"):
        return color["hex"].casefold() == query
    name = color["name"].casefold()
    return query in name if partial_name else name == query


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    palette = commands.add_parser("palette", help="look up a numbered palette")
    palette.add_argument("number", type=int)
    colors = commands.add_parser("colors", help="look up swatches by name or hex")
    colors.add_argument("query", nargs="?", default="")
    colors.add_argument("--book", type=str.upper, choices=tuple(BOOKS))
    colors.add_argument("--near", help="rank closest swatches to a hex color")
    colors.add_argument("--limit", type=int, help="maximum number of swatches to return")
    find = commands.add_parser("find", help="find palettes containing all supplied swatches")
    find.add_argument("swatches", nargs="*", help="exact swatch names or full hex codes")
    find.add_argument("--size", type=int, choices=(2, 3, 4))
    find.add_argument(
        "--min-contrast",
        type=float,
        help="minimum WCAG contrast ratio (1 to 21) between at least two swatches",
    )
    args = parser.parse_args()

    if args.command == "colors" and args.limit is not None and args.limit <= 0:
        parser.error("--limit must be positive")
    if args.command == "find" and args.min_contrast is not None:
        if not 1 <= args.min_contrast <= 21:
            parser.error("--min-contrast must be between 1 and 21")

    target_lab = None
    if args.command == "colors" and args.near is not None:
        try:
            target_lab = srgb_to_lab(parse_hex(args.near))
        except ValueError:
            parser.error(f"invalid hex color: {args.near}")

    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    if args.command == "colors":
        query = args.query.strip().casefold()
        result = []
        for color in catalog:
            book = BOOKS[color["swatch"]]
            if (args.book is None or book == args.book) and matches(
                color, query, partial_name=True
            ):
                entry = color.copy()
                del entry["swatch"]
                item = {"book": book, **entry}
                if target_lab is not None:
                    item["distance"] = math.dist(srgb_to_lab(color["rgb"]), target_lab)
                result.append(item)
        if target_lab is not None:
            result.sort(key=lambda item: item["distance"])
        if args.limit is not None:
            result = result[: args.limit]
        if target_lab is not None:
            for item in result:
                item["distance"] = round(item["distance"], 2)
    else:
        palettes = {}
        palette_rgbs = {}
        for color in catalog:
            swatch = {"name": color["name"], "hex": color["hex"]}
            rgb = tuple(color["rgb"])
            for number in color["combinations"]:
                palettes.setdefault(number, []).append(swatch)
                palette_rgbs.setdefault(number, []).append(rgb)

        if args.command == "palette":
            if args.number not in palettes:
                parser.error(f"unknown palette number: {args.number}")
            result = {"number": args.number, "colors": palettes[args.number]}
        else:
            queries = [swatch.strip().casefold() for swatch in args.swatches]
            result = [
                {"number": number, "colors": swatches}
                for number, swatches in sorted(palettes.items())
                if (args.size is None or len(swatches) == args.size)
                and (
                    args.min_contrast is None
                    or max_contrast(palette_rgbs[number]) >= args.min_contrast
                )
                and all(any(matches(color, query) for color in swatches) for query in queries)
            ]

    print(json.dumps(result))


if __name__ == "__main__":
    main()
