# Data Source

The bundled `colors.json` preserves the spellings, values, and row order in Benjamin Elwyn’s dataset, with a final newline added for repository
formatting.
The palette lookup uses the row order to reconstruct the swatch order of each numbered combination.
Books A–F correspond to `swatch` values 0–5.
See the [pinned source JSON](https://github.com/bravokiloecho/color-combinations-sanzo-wada-public/blob/dd71d8452a98332541d294eb649b85ae58bb71bd/src/data/colors.json).

The palettes come from Sanzo Wada’s *A Dictionary of Color Combinations*, published by Seigensha.
Dain M. Blodorn Kim compiled the original open-source data.
Matt DesLauriers corrected entries and derived the screen values from CMYK using U.S. Web Coated (SWOP) v2 and sRGB IEC61966-2.1 profiles.
The Lab values use a D50 illuminant.
Screen values approximate the printed swatches.
See [Original compilation](https://github.com/dblodorn/sanzo-wada) and
[Conversion details](https://github.com/mattdesl/dictionary-of-colour-combinations#cmyk-to-rgb).

## License Notices

- [Benjamin Elwyn](LICENSE-elwyn.txt)
- [Matt DesLauriers](LICENSE-deslauriers.txt)
- [Dain Blodorn](LICENSE-blodorn.txt)
