"""Query the bundled Sanzo Wada palette catalog."""

import argparse
import json
import math
import re
import sys
from itertools import permutations
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr

CATALOG = Path(__file__).resolve().parents[1] / "references" / "colors.json"
PALETTE_TAGS = CATALOG.with_name("palette-tags.json")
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


def ciede2000(lab_a, lab_b):
    """Return ΔE00 with unit weights, using Sharma, Wu, and Dalal (2005)."""
    lightness_a, a_a, b_a = lab_a
    lightness_b, a_b, b_b = lab_b
    mean_chroma_power = ((math.hypot(a_a, b_a) + math.hypot(a_b, b_b)) / 2) ** 7
    correction = 0.5 * (1 - math.sqrt(mean_chroma_power / (mean_chroma_power + 25**7)))
    a_a *= 1 + correction
    a_b *= 1 + correction
    chroma_a, chroma_b = math.hypot(a_a, b_a), math.hypot(a_b, b_b)
    hue_a = math.degrees(math.atan2(b_a, a_a)) % 360 if chroma_a else 0
    hue_b = math.degrees(math.atan2(b_b, a_b)) % 360 if chroma_b else 0

    hue_delta = hue_b - hue_a
    hue_sum = hue_a + hue_b
    if not chroma_a or not chroma_b:
        hue_delta = 0
        mean_hue = hue_sum
    elif abs(hue_delta) <= 180:
        mean_hue = hue_sum / 2
    else:
        hue_delta -= math.copysign(360, hue_delta)
        mean_hue = (hue_sum + 360 if hue_sum < 360 else hue_sum - 360) / 2
    hue_difference = 2 * math.sqrt(chroma_a * chroma_b) * math.sin(math.radians(hue_delta / 2))

    mean_chroma = (chroma_a + chroma_b) / 2
    lightness_offset_squared = ((lightness_a + lightness_b) / 2 - 50) ** 2
    hue_weight = (
        1
        - 0.17 * math.cos(math.radians(mean_hue - 30))
        + 0.24 * math.cos(math.radians(2 * mean_hue))
        + 0.32 * math.cos(math.radians(3 * mean_hue + 6))
        - 0.20 * math.cos(math.radians(4 * mean_hue - 63))
    )
    rotation_angle = 30 * math.exp(-((mean_hue - 275) / 25) ** 2)
    rotation = -2 * math.sin(math.radians(2 * rotation_angle)) * math.sqrt(
        mean_chroma**7 / (mean_chroma**7 + 25**7)
    )
    lightness_term = (lightness_b - lightness_a) / (
        1 + 0.015 * lightness_offset_squared / math.sqrt(20 + lightness_offset_squared)
    )
    chroma_term = (chroma_b - chroma_a) / (1 + 0.045 * mean_chroma)
    hue_term = hue_difference / (1 + 0.015 * mean_chroma * hue_weight)
    return math.sqrt(
        lightness_term**2
        + chroma_term**2
        + hue_term**2
        + rotation * chroma_term * hue_term
    )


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
    if query.startswith("#") or re.fullmatch(r"[0-9a-f]{6}", query):
        return color["hex"].casefold() == "#" + query.removeprefix("#")
    name = color["name"].casefold()
    return query in name if partial_name else name == query


def contains_all_swatches(swatches, queries):
    """Return True if each query matches a distinct swatch in the palette."""
    matched = {
        next((i for i, color in enumerate(swatches) if matches(color, query)), None)
        for query in queries
    }
    return None not in matched and len(matched) == len(queries)


def palette_svg(number, swatches):
    """Render a numbered palette as a standalone SVG."""
    padding, swatch_width, gap, height = 16, 200, 12, 192
    width = 2 * padding + len(swatches) * (swatch_width + gap) - gap
    title = f"Palette {number}"
    title_id, description_id = f"palette-{number}-title", f"palette-{number}-desc"
    description = escape(", ".join(f'{swatch["name"]} ({swatch["hex"]})' for swatch in swatches))
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-labelledby="{title_id}" '
        f'aria-describedby="{description_id}">',
        f'  <title id="{title_id}">{title}</title>',
        f'  <desc id="{description_id}">{description}</desc>',
        '  <rect width="100%" height="100%" fill="white"/>',
        f'  <text x="{padding}" y="30" font-family="sans-serif" '
        f'font-size="20" font-weight="bold">{title}</text>',
        '  <g font-family="monospace" font-size="13" fill="#222">',
    ]
    for index, swatch in enumerate(swatches):
        x = padding + index * (swatch_width + gap)
        name, hex_code = escape(swatch["name"]), swatch["hex"]
        lines.extend([
            f'    <rect x="{x}" y="44" width="{swatch_width}" height="88" '
            f'fill={quoteattr(hex_code)} stroke="#ddd"/>',
            f'    <text x="{x}" y="154">{name}</text>',
            f'    <text x="{x}" y="174">{escape(hex_code)}</text>',
        ])
    return "\n".join([*lines, '  </g>', '</svg>'])


def palette_css(swatches, rgbs, assignments):
    """Return CSS custom properties and the contrast ratio for mapped body text."""
    roles = {}
    for assignment in assignments:
        role, _, query = assignment.partition("=")
        query = query.strip().casefold()
        if not query or re.fullmatch(r"[a-z][a-z0-9-]*", role) is None:
            raise ValueError(f"expected ROLE=SWATCH with a lowercase role name, got {assignment!r}")
        if role in roles:
            raise ValueError(f"duplicate CSS role: {role}")
        index = next((i for i, swatch in enumerate(swatches) if matches(swatch, query)), None)
        if index is None:
            raise ValueError(f"swatch for {role} is not in this palette: {query!r}")
        roles[role] = index

    lines = [":root {"]
    for role, index in sorted(roles.items(), key=lambda item: (item[1], item[0])):
        lines.append(f'  --{role}: {swatches[index]["hex"]};')
    lines.append("}")

    ratio = None
    if "text" in roles and "background" in roles:
        ratio = contrast_ratio(rgbs[roles["text"]], rgbs[roles["background"]])
    return "\n".join(lines), ratio


def rank_palettes(palettes, catalog, seeds, distance, limit):
    labs = {color["hex"]: srgb_to_lab(color["rgb"]) for color in catalog}
    distances = []
    for seed in seeds:
        seed_lab = srgb_to_lab(seed)
        distances.append({hex_code: distance(seed_lab, lab) for hex_code, lab in labs.items()})

    ranked = []
    for palette in palettes:
        swatches = palette["colors"]
        costs = [[row[swatch["hex"]] for swatch in swatches] for row in distances]
        score, indexes = min(
            (math.fsum(row[index] for row, index in zip(costs, indexes)), indexes)
            for indexes in permutations(range(len(swatches)), len(seeds))
        )
        ranked.append((score, palette["number"], indexes, costs, palette))

    ranked.sort(key=lambda entry: entry[:2])
    return [
        {
            **palette,
            "distance": round(score, 2),
            "assignments": [
                {
                    "seed": "#" + bytes(seed).hex(),
                    "swatch_index": index,
                    "distance": round(row[index], 2),
                }
                for seed, index, row in zip(seeds, indexes, costs)
            ],
        }
        for score, _, indexes, costs, palette in ranked[:limit]
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    palette = commands.add_parser("palette", help="look up a numbered palette")
    palette.add_argument("number", type=int)
    palette_output = palette.add_mutually_exclusive_group()
    palette_output.add_argument(
        "--contrast", action="store_true", help="include the pairwise contrast matrix"
    )
    palette_output.add_argument("--svg", action="store_true", help="render a labeled SVG preview")
    palette_output.add_argument("--css", action="extend", nargs="+", metavar="ROLE=SWATCH",
                                help="export CSS custom properties")
    colors = commands.add_parser("colors", help="look up swatches by name or hex")
    colors.add_argument("query", nargs="?", default="")
    colors.add_argument("--book", type=str.upper, choices=tuple(BOOKS))
    colors.add_argument("--near", help="rank closest swatches to a hex color")
    find = commands.add_parser("find", help="find palettes containing all supplied swatches")
    find.add_argument("swatches", nargs="*", help="exact swatch names or full hex codes")
    find.add_argument("--tag", type=str.casefold, help="filter by a curated palette tag")
    rank = commands.add_parser("rank", help="rank palettes by distance to seed colors")
    rank.add_argument("seeds", nargs="+", metavar="HEX", help="one to four seed hex colors")
    metrics = {"cie76": math.dist, "ciede2000": ciede2000}
    for command in (colors, rank):
        command.add_argument(
            "--metric", choices=metrics, help="color distance metric (default: cie76)"
        )
        command.add_argument("--limit", type=int, help="maximum number of results to return")
    for command in (find, rank):
        command.add_argument("--size", type=int, choices=(2, 3, 4))
        command.add_argument(
            "--min-contrast",
            type=float,
            help="minimum WCAG contrast ratio (1 to 21) between at least two swatches",
        )
    args = parser.parse_args()

    if args.command in ("colors", "rank") and args.limit is not None and args.limit <= 0:
        parser.error("--limit must be positive")
    if args.command in ("find", "rank") and args.min_contrast is not None:
        if not 1 <= args.min_contrast <= 21:
            parser.error("--min-contrast must be between 1 and 21")

    target_lab = None
    seeds = []
    try:
        if args.command == "colors" and args.near is not None:
            target_lab = srgb_to_lab(parse_hex(args.near))
        if args.command == "rank":
            if len(args.seeds) > 4:
                parser.error("rank accepts at most four seed colors")
            if args.size is not None and len(args.seeds) > args.size:
                parser.error("--size must be at least the number of seed colors")
            seeds = [parse_hex(seed) for seed in args.seeds]
    except ValueError as error:
        parser.error(str(error))

    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    if args.command == "colors":
        if args.metric is not None and target_lab is None:
            parser.error("--metric requires --near for colors")
        distance = metrics[args.metric or "cie76"]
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
                    item["distance"] = distance(srgb_to_lab(color["rgb"]), target_lab)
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
            swatches = palettes[args.number]
            if args.svg:
                print(palette_svg(args.number, swatches))
                return
            if args.css is not None:
                try:
                    css, ratio = palette_css(swatches, palette_rgbs[args.number], args.css)
                except ValueError as error:
                    palette.error(str(error))
                if ratio is not None:
                    status = "meets" if ratio >= 4.5 else "below"
                    print(
                        f"Text/background contrast is {ratio:.3f}:1 "
                        f"({status} the 4.5:1 threshold for normal text).",
                        file=sys.stderr,
                    )
                print(css)
                return
            result = {"number": args.number, "colors": swatches}
            if args.contrast:
                rgbs = palette_rgbs[args.number]
                result["contrast"] = [
                    [contrast_ratio(first, second) for second in rgbs] for first in rgbs
                ]
        else:
            queries = (
                [swatch.strip().casefold() for swatch in args.swatches]
                if args.command == "find"
                else []
            )
            tagged_numbers = None
            if args.command == "find" and args.tag is not None:
                tags = json.loads(PALETTE_TAGS.read_text(encoding="utf-8"))
                tagged_numbers = {
                    int(number) for number, labels in tags.items() if args.tag in labels
                }
                if not tagged_numbers:
                    available = ", ".join(
                        sorted({tag for labels in tags.values() for tag in labels})
                    )
                    find.error(f"unknown palette tag {args.tag!r}. Available tags: {available}")
            result = [
                {"number": number, "colors": swatches}
                for number, swatches in sorted(palettes.items())
                if (args.size is None or len(swatches) == args.size)
                and (tagged_numbers is None or number in tagged_numbers)
                and len(swatches) >= len(seeds)
                and (
                    args.min_contrast is None
                    or max_contrast(palette_rgbs[number]) >= args.min_contrast
                )
                and contains_all_swatches(swatches, queries)
            ]
            if args.command == "rank":
                metric = metrics[args.metric or "cie76"]
                result = rank_palettes(result, catalog, seeds, metric, args.limit)

    print(json.dumps(result))


if __name__ == "__main__":
    main()
