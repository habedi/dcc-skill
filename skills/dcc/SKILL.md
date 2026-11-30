---
name: dcc
description: Select, look up, and apply color palettes from Sanzo Wada's A Dictionary of Color Combinations for UI/UX design, web theming, game art and shaders, brand systems, and color lookups.
license: Apache-2.0 AND MIT
metadata:
  version: "0.4.0"
---

# Dictionary of Color Combinations

Use the bundled catalog for exact names and values.
It covers combinations 1–348 in order, with two colors in 1–120, three in 121–240, and four in 241–348.

## Look Up Colors and Palettes

Run these commands with paths relative to this skill directory.
The script works offline and returns JSON by default.

```sh
python3 scripts/dcc.py palette 241 --contrast
python3 scripts/dcc.py palette 241 --svg > palette-241.svg
python3 scripts/dcc.py colors "eugenia red"
python3 scripts/dcc.py colors --book D "#0093a5"
python3 scripts/dcc.py colors --near "#2563eb" --metric ciede2000 --limit 5
python3 scripts/dcc.py find --size 3 "Cerulian Blue" "#f9c1ce"
python3 scripts/dcc.py find --size 3 --min-contrast 4.5 "Cerulian Blue"
python3 scripts/dcc.py find --tag earthy --size 4 --min-contrast 4.5
python3 scripts/dcc.py rank "#2563eb" "#ffefae" --size 3 --min-contrast 4.5 --limit 5
```

- `palette` returns the numbered palette and its ordered swatch names and hex values. Add `--contrast` for the `contrast` matrix. Rows and columns
  follow swatch order, and the ratios are unrounded. Use `--svg` to write a standalone preview with the palette number, swatch names, and hex values
  in source order. Request each output format in a separate call.
- `colors` searches names by case-insensitive substring or matches a full hex code with an optional leading `#`. It returns hex, RGB, CMYK, Lab, book, and
  combination numbers. Use `--near HEX` with six hex digits and an optional leading `#`. Distances use Euclidean Lab (`cie76`) by default. Use
  `--metric ciede2000` for CIEDE2000. Both metrics convert the screen sRGB values to D50 Lab. Use `--limit N` to cap results.
- `find` takes exact swatch names or full hex codes, ignores case, and requires every supplied swatch to be present. Use `--size` to filter by palette
  size and `--min-contrast RATIO` (1 to 21) to require at least one swatch pair meeting that ratio. Use `--tag botanical`, `--tag earthy`, or
  `--tag industrial` to narrow any search to a curated selection. Omit swatches to browse by filter alone. Use `colors` to resolve spellings.
- `rank` accepts one to four seed hex colors and assigns each to a distinct swatch. It sorts by the lowest total distance, then by palette number
  for ties, before rounding scores. `assignments` follow seed order and give the zero-based `swatch_index` and the distance for each match. Use
  `--metric` and `--limit` as with `colors`, and `--size` and `--min-contrast` as with `find`.
- If Python is unavailable, read [references/colors.json](references/colors.json). Collect records whose `combinations` contain the requested number
  in file order. The `swatch` field is the zero-based book index (A–F).

## Apply a Palette

For a UI/UX or design brief, select a few catalog palettes by size, contrast, and relevant swatches, then explain how each fits the brief.
Use `find --tag` for these starting points. `botanical` suggests foliage and flowers, `earthy` suggests soil, clay, and stone, and `industrial`
suggests steel, concrete, and safety markings. [Palette tags](references/palette-tags.json) are editorial selections keyed by combination number.
If starting from brand or seed colors, use `rank` to compare palettes against all the seed colors. Use `find` when a specific Wada swatch must appear.

Give the palette number and preserve swatch order and source spellings in the lookup.
Map the swatches to UI roles and CSS tokens using a 60–30–10 visual weight balance:

- **2-color palettes (1–120):** Assign the lighter or more neutral swatch as background or surface, and the stronger swatch as primary accent or ink.
- **3-color palettes (121–240):** Assign background, primary or surface, and accent.
- **4-color palettes (241–348):** Assign background, surface or border, primary, and accent or highlight.

Use `palette NUMBER --css ROLE=SWATCH ...` to export those assignments as CSS custom properties in source swatch order. Start each role with a
lowercase letter and use lowercase letters, digits, and hyphens. Use exact swatch names or full hex codes with an optional leading `#`. When both `text` and
`background` are assigned, the command reports their ratio and whether it meets 4.5:1 for normal text on stderr. The CSS goes to stdout.

```sh
python3 scripts/dcc.py palette 241 --css 'background=#ffefae' 'text=Dark Medici Blue' 'accent=#dd4027' > palette-241.css
```

Use `palette NUMBER --contrast` to check the swatch pairs assigned to adjacent UI roles. Check the actual rendered colors if you use opacity or
derive new colors. WCAG AA calls for at least 4.5:1 for normal text, 3:1 for large text, and 3:1 for visual information needed to identify applicable
UI components and states against adjacent colors.
Many Wada palettes are mid-tone combinations without a high-contrast text/background pair.
When that happens, keep the Wada swatches for surfaces, borders, primaries, and accents, and derive a tinted light or dark neutral for the page
background or body text.
Label any derived neutral, opacity, or lightness tweak as an adaptation.

Use the stored sRGB hex or RGB values for screen work and game HUDs.
For game engines and shaders, divide each RGB channel by 255 to get a normalized sRGB vector, and convert to linear RGB only when the shader or
material expects it.
For game art, biomes, and pixel-art sprites, map 2-, 3-, and 4-color palettes to skybox or background, terrain or mid-ground, character or focal
elements, and interactive or hazard highlights.
For print, the CMYK values are source transcriptions.
Dull Violet Black has magenta recorded as 106. Verify it against the intended print reference before use.

Read [references/source.md](references/source.md) when the user asks about provenance or color conversion.
