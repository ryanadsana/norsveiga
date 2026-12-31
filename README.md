# Norsveiga

![Specimen](documentation/norsveiga-specimen-portrait.svg)

Norsveiga is a sans-serif typeface designed by Ryan Adsana. It was developed in 2016 for personal use and released
in 2026 as a variable font. It is an experimental sans-serif typeface exhibiting geometric mathematical precision
without rigid construction, humanist organic forms without excessive stroke variation, and neo-grotesque balanced
proportions without constricted apertures, inspired by Futura, Gill Sans, and Helvetica, with influences from Erbar,
Johnston, and Akzidenz-Grotesk.

## Download

Download [Norsveiga.zip](https://github.com/ryanadsana/norsveiga/releases/latest) from the latest release. It holds:

- `variable/`: the two variable fonts, upright and italic, with every weight from 100 to 900 and every optical size
  from 5 to 144.
- `ttf/` and `otf/`: the 18 static fonts, Thin to Black, each with an italic.
- `webfonts/`: the fonts as WOFF2, for websites.
- `OFL.txt`: the license.

## Install

### Install via NPM

For websites and web apps. The package holds both variable fonts as WOFF2: every weight from 100 to 900, the
italics, every optical size, and all 24 OpenType features.

```sh
npm install norsveiga
```

Import it once, in your app's entry file:

```js
import "norsveiga";
```

Then set the font family:

```css
font-family: "Norsveiga", sans-serif;
```

In a stylesheet, `@import "norsveiga";` works too.

### Install on Your Computer

From the [.zip](#download), install one set of fonts, not both: the two variable fonts in apps that support variable
fonts, or the 18 static fonts, TTF or OTF, in apps that do not.

- **macOS:** double-click each font and choose **Install Font**, or drag the fonts into Font Book.
- **Windows:** select the font files, right-click, and choose **Install for all users**.
- **Linux:** copy the fonts to `~/.local/share/fonts`, then run `fc-cache -f`.

### Host on Your Website

Upload the two variable WOFF2 files from the .zip, then add these rules to your stylesheet:

```css
@font-face {
  font-family: "Norsveiga";
  font-style: normal;
  font-weight: 100 900;
  font-display: swap;
  src: url("Norsveiga[opsz,wght].woff2") format("woff2");
}
@font-face {
  font-family: "Norsveiga";
  font-style: italic;
  font-weight: 100 900;
  font-display: swap;
  src: url("Norsveiga-Italic[opsz,wght].woff2") format("woff2");
}
```

## Technical Details

| Property | Value |
| --- | --- |
| Glyphs | 3,267 in each variable font and 3,257 in each static font, 2,501 of them Unicode characters |
| Units per em | 2000 |
| Variable axes | Optical Size (`opsz`) 5 to 144, default 14; Weight (`wght`) 100 to 900, default 400, with nine named instances |
| Italic | Its own variable font, linked to the upright by the `ital` axis of the STAT table; slanted 9.46° |
| Style classification | Sans-serif |
| x-height | 999 units in Thin, 1029 in Regular, 1079 in Black (at optical size 14); the Regular's 1068 at 5, 1061 at 6 and 988 at 144 |
| Cap height | 1440 units |
| Ascender | 1550 units (h, d) |
| Descender | −460 units (p) |
| Overshoot | 26 units for round shapes, 52 for pointed ones |
| Line metrics | Ascender 2151, descender −711, line gap 0 (typo and hhea, with Use Typo Metrics on) |
| Vendor ID | `MRPS` |
| Version | 1.000 |
| Formats | Variable TrueType (`fonts/variable`), static TrueType hinted with ttfautohint (`fonts/ttf`), static OpenType CFF (`fonts/otf`), WOFF2 (`fonts/webfonts`) |
| OpenType scripts | Latin, Cyrillic, Greek, and Coptic, with forms for Azerbaijani, Catalan, Crimean Tatar, Dutch, Kazakh, Marshallese, Moldovan, Romanian, Tatar, and Turkish |

## Styles

Nine weights, each with an italic:

| Weight | Upright | Italic |
| --- | --- | --- |
| 100 | Thin | Thin Italic |
| 200 | ExtraLight | ExtraLight Italic |
| 300 | Light | Light Italic |
| 400 | Regular | Italic |
| 500 | Medium | Medium Italic |
| 600 | SemiBold | SemiBold Italic |
| 700 | Bold | Bold Italic |
| 800 | ExtraBold | ExtraBold Italic |
| 900 | Black | Black Italic |

The variable fonts `Norsveiga[opsz,wght].ttf` and `Norsveiga-Italic[opsz,wght].ttf` cover the whole weight range (100
to 900) and every optical size (5 to 144).

## Optical Sizes

Norsveiga is drawn for the size it is read at, from fine print to billboards. Its optical size axis runs from 5 to
144, and the text size, 14, is the design as drawn:

| Optical size | For | How it is drawn |
| --- | --- | --- |
| 5 | Fine Print: footnotes, legal text, the smallest captions | The lowercase 3.6% taller, the spacing looser, the light weights heavier and the heavy weights lighter, so they hold together and keep their counters open |
| 6 | Captions, small print | The same changes a little milder: the lowercase 3% taller |
| 14 | Text | As drawn |
| 144 | Headlines, posters, billboards | The lowercase 4% lower, its horizontal strokes finer, the spacing tighter |

Between them the change follows the logarithm of the size. Browsers set the optical size from the font size by
themselves (`font-optical-sizing: auto`, the default). The static fonts are the text size.

## OpenType Features

| Feature | What it does |
| --- | --- |
| `kern`, `mark`, `mkmk` | Kerning and accent positioning |
| `liga` | fi, fl, ffi, ffl and ft ligatures |
| `calt` | A raised colon between figures (12:30) and dashes centred between capitals |
| `case` | Punctuation and accents set for capitals |
| `smcp`, `c2sc` | Small capitals |
| `cpsp` | Capital spacing |
| `locl` | Catalan l·l, Dutch íj́, Marshallese, Romanian and Moldovan, Turkic dotted i |
| `ccmp` | Soft-dotted letters (i j į ị ḭ ɨ ɉ ʝ і ј ϳ) lose their dot under accents; accents typed in pairs take the designed stacks (Vietnamese, macron with acute or grave); polytonic Greek breathings with accents; a tone mark with the dot above right on o (Pe̍h-ōe-jī) |
| `tnum`, `pnum` | Tabular and proportional figures |
| `frac`, `numr`, `dnom` | Fractions |
| `sups`, `subs`, `sinf` | Superiors and inferiors |
| `ordn` | Ordinals |
| `zero` | Slashed zero |
| `aalt` | Access to all alternates |
| `rclt` | In the variable fonts, ₩ ⱥ ⱦ ₦ ₭ ᵲ ᵶ change to their heavier or lighter drawing at the weight where a bar or stroke end passes through another stroke |

## Building

The fonts are built from the sources by [gftools builder](https://github.com/googlefonts/gftools), the Google Fonts
build tool, and finished by the scripts in `scripts/`. With Python 3.12 and `make` (on macOS, Linux, or WSL on
Windows):

```
make build   # the fonts, into fonts/
make test    # Fontspector with the Google Fonts profile: out/fontspector/
make proof   # HTML proofs: out/proof/
```

`make build` installs the tools pinned in `requirements.txt` into `venv/`. `make test` and `make proof` use
[Fontspector](https://github.com/fonttools/fontspector) and [diffenator3](https://github.com/googlefonts/diffenator3),
installed with `cargo binstall fontspector diffenator3`. GitHub Actions runs all three on every push
(`.github/workflows/build.yaml`) and keeps the fonts and the reports as a downloadable artifact.

## Changelog

**1.000** (October 8, 2026): First Release.

## License

This Font Software is licensed under the SIL Open Font License, Version 1.1. This license is copied in
[OFL.txt](OFL.txt), and is also available with a FAQ at <https://openfontlicense.org>.
