<div align="center">

<picture>
    <img alt="DCC Skill" src="docs/assets/images/dcc-book.png" width="30%">
</picture>
<br>

<h2>DCC Skill</h2>

[![Tests](https://img.shields.io/github/actions/workflow/status/habedi/dcc-skill/tests.yml?branch=main&label=tests&style=flat&labelColor=282c34&logo=github)](https://github.com/habedi/dcc-skill/actions/workflows/tests.yml)
[![License](https://img.shields.io/badge/license-Apache--2.0-507ec6?style=flat&labelColor=282c34&logo=open-source-initiative&logoColor=white)](#license)
[![Version](https://img.shields.io/badge/version-0.3.0-yellow?style=flat&labelColor=282c34)](skills/dcc/SKILL.md)

</div>

---

The DCC skill gives AI agents offline access to Sanzo Wada's *A Dictionary of Color Combinations*.

### Key Features

* 348 color palettes and 159 swatches in hex, RGB, CMYK, and Lab.
* Theme UI, web apps, and games with 2-, 3-, and 4-color combinations.
* Match a hex color to Wada swatches, or rank palettes against up to four seed colors.
* Browse curated `botanical`, `earthy`, and `industrial` palettes.
* Filter by WCAG contrast and palette size, and inspect every contrast pair in a palette.
* Export a numbered palette as a labeled SVG preview or CSS custom properties.

---

### Quickstart

Copy the [`skills/dcc/`](skills/dcc/) directory into your project's skills directory where your agents can see it.
For example, for Claude Code, Codex, and Antigravity that would be:

* **Claude Code**: `.claude/skills/`
* **Codex**: `.agents/skills/`
* **Antigravity**: `.agents/skills/`

#### Example Usages

* **UI theming from a brand color**
  > My primary color is `#2563eb`. Use the DCC skill to find the closest Sanzo Wada swatch, pick a 3-color palette with good contrast, and map it to
  > CSS variables for background, surface, text, and accent.
* **Dashboard or page theme**
  > Use the DCC skill to propose two 4-color palettes for a web dashboard. Keep swatch order intact and check WCAG contrast for body text.
* **Game art, biomes, and shaders**
  > Use the DCC skill to pick a 4-color palette for a desert ruin level in Godot. Map the swatches to sky, terrain, architecture, and collectible
  > highlights, and provide normalized sRGB vectors.
* **Direct palette lookup**
  > Use the DCC skill to look up palette 241 and map its swatches to a web page layout.

Additionally, you can query the dataset directly from the repository root:

```sh
# Look up a numbered palette in swatch order
python3 skills/dcc/scripts/dcc.py palette 241

# Show the palette's WCAG contrast matrix in swatch order
python3 skills/dcc/scripts/dcc.py palette 241 --contrast

# Save a labeled SVG preview
python3 skills/dcc/scripts/dcc.py palette 241 --svg > palette-241.svg

# Export CSS roles and report text contrast on stderr
python3 skills/dcc/scripts/dcc.py palette 241 --css 'background=#ffefae' 'text=Dark Medici Blue' 'accent=#dd4027' > palette-241.css

# Search swatches by name or hex
python3 skills/dcc/scripts/dcc.py colors 'eugenia red'

# Find the closest Wada swatches using CIEDE2000
python3 skills/dcc/scripts/dcc.py colors --near '#2563eb' --metric ciede2000 --limit 5

# Find 3-color palettes containing a swatch, filtered by WCAG contrast
python3 skills/dcc/scripts/dcc.py find --size 3 --min-contrast 4.5 'Cerulian Blue'

# Browse earthy 4-color palettes with a pair at 4.5:1 or higher
python3 skills/dcc/scripts/dcc.py find --tag earthy --size 4 --min-contrast 4.5

# Rank 3-color palettes against two seed colors
python3 skills/dcc/scripts/dcc.py rank '#2563eb' '#ffefae' --size 3 --limit 5
```

---

### License

The DCC skill and the code in this repository are available under Apache License, Version 2.0 (see [LICENSE](LICENSE)).
The bundled color data is available under the MIT license (see the [data source and notices](skills/dcc/references/source.md) for more information).
