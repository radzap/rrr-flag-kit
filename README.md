# rrr-flag-kit

255 colour country flags at 3:2: all 249 ISO 3166-1 entries, plus the EU, the UN, Kosovo, England, Scotland and Wales. They ship as:

| Format | File | Use it in |
| --- | --- | --- |
| SVG | `dist/svg/<code>.svg` | Web, desktop apps, design tools (about 0.2–3 KiB each) |
| WOFF2 | `dist/fonts/rrr-flag-kit.woff2` | Browsers, Electron, webviews (about 28 KiB for all flags) |
| TTF | `dist/fonts/rrr-flag-kit.ttf` | Windows, Linux, Qt, GTK, installable desktop font |
| CSS | `dist/css/*.css` | Icon classes, SVG classes, flag-emoji polyfill |
| JSON | `dist/rrr-flag-kit.json` | Names, ISO codes, codepoints, emoji sequences |

The fonts are **COLRv0** colour fonts. Each flag is made of flat colour layers, which render in Chrome, Edge, Firefox and Safari, in DirectWrite on Windows 8.1 and later, and in FreeType on Linux.

## Web

### Icon font with Private Use Area codepoints

```html
<link rel="stylesheet" href="css/rrr-flag-kit.css">
<i class="fi fi-sk"></i> Slovakia
```

Every method draws the flag the same size: `0.7em` tall (about the height of a capital M), `1.05em` wide, sitting on the text baseline. It follows `font-size`, so a flag in 16 px text is about 11 × 17 px. Flags that come from emoji also get a little space on each side, so two flags in a row don't touch.

### SVG background images

```html
<link rel="stylesheet" href="css/rrr-flag-kit-svg.css">
<span class="fs fs-sk"></span>
```

### Fixing flag emoji in Chrome and Edge on Windows

Windows ships no flag emoji, so 🇸🇰 shows up as the letters "SK". `rrr-flag-kit-emoji.css` declares the font with a `unicode-range` that covers only the regional indicators and the England, Scotland and Wales tag sequences. Every other character falls through to your normal fonts, so ordinary emoji such as 😀 are unaffected.

```html
<link rel="stylesheet" href="css/rrr-flag-kit-emoji.css">
<style> body { font-family: "rrr-flag-kit Emoji", system-ui, sans-serif; } </style>
```

You can also put `class="fi-emoji"` on specific elements instead. This applies on every platform, so macOS and iOS will show these flags too, not Apple's.

## Desktop

* **Windows / Linux:** install `rrr-flag-kit.ttf`, or load it privately in your app (`AddFontResourceEx`, `QFontDatabase::addApplicationFont`, fontconfig). Then draw text in the `rrr-flag-kit` family using the codepoint from the JSON file. For Slovakia that is `"\uE0CA"`.
* Colour needs a renderer that supports colour fonts:
  * DirectWrite or Direct2D with `D2D1_DRAW_TEXT_OPTIONS_ENABLE_COLOR_FONT`, which includes WinUI and UWP
  * Chromium, so Electron, CEF and WebView2
  * Qt 6 on Windows, through DirectWrite
  * Cairo or Pango with FreeType 2.10 or newer
* GDI, classic WinForms and WPF have no colour font support. They draw a single-colour silhouette instead, so use the SVG files there.

## Codepoints

* Every flag has a fixed Private Use Area codepoint, starting at U+E001. The full list is in [metadata/codepoints.json](metadata/codepoints.json).
* **A codepoint never changes between releases.** The build only adds new flags at the end, and you must commit the updated file. CI fails if you forget.
* The font also maps the emoji sequences:
  * regional-indicator pairs such as U+1F1F8 U+1F1F0 → `sk`
  * tag sequences for `gb-eng`, `gb-sct` and `gb-wls`
  * These are `ccmp` ligatures, so they cannot be switched off with `font-variant-ligatures`.

## React

The npm package [`rrr-flag-kit-react`](packages/react/README.md) contains `<Flag>` for font icons and `<FlagBackground>` for SVG backgrounds, plus typed flag data. It bundles the fonts, SVGs and CSS from this build.

```sh
cd packages/react && npm install && npm run build && npm test   # after python build/build.py
```

## Building

You need Python 3.11 or newer (CI uses 3.15) and, for the React package, Node.js 20 or newer (CI uses 26 LTS).

On Windows, one command rebuilds everything. It cleans the old output, sets up `.venv`, builds the kit, then builds and tests the React package:

```bat
build.bat          :: everything
build.bat fonts    :: only fonts, CSS, SVG and JSON (no Node.js needed)
```

Manually, or on Linux and macOS:

```sh
python -m venv .venv
.venv/Scripts/pip install -r build/requirements.txt   # Windows   (Linux/macOS: .venv/bin/pip)
.venv/Scripts/python build/build.py                   # writes dist/
.venv/Scripts/python build/build.py --check           # validate sources only
```

The fonts, CSS, JSON and React build output are always generated from `svg/`. They are git-ignored (`*.ttf`, `*.woff2`, `dist/`), and CI fails if any of them get committed, so they can never go stale.

GitHub Actions (`.github/workflows/build.yml`):

* **Every push and pull request:** builds the kit and the React package, runs the tests, and checks that the codepoint map is committed and that the version numbers match. It uploads `dist/` and the release files as artifacts.
* **Run it manually** on `main` (**Actions → build → Run workflow**) to also release. It creates the tag `vX.Y.Z` from the package version and publishes exactly the files it just built and tested:
  * a **GitHub Release** with `rrr-flag-kit-X.Y.Z.zip`, `rrr-flag-kit.ttf`, `rrr-flag-kit.woff2` and the React tarball
  * **npm** as `rrr-flag-kit-react`, through trusted publishing, so no token is stored
  * **GitHub Packages** as `@radzap/rrr-flag-kit-react`

  If `vX.Y.Z` already exists on a different commit, the release stops and tells you to bump the version. Re-running on the same commit is safe, because versions that are already published are skipped.

To release, set the same version in `build/build.py` (`VERSION`) and `packages/react/package.json`. Commit and push to `main`, then click **Run workflow**. With the GitHub CLI: `gh workflow run build.yml --ref main`.

## Adding or changing a flag

1. Edit or add `svg/<code>.svg`. The file must follow these rules:
   * The `viewBox` must be 3:2. The existing flags use `0 0 30 20`.
   * Use only filled shapes with `#rgb` or `#rrggbb` colours, with no gradients. Strokes, `<use>`, transforms and clip paths are fine, because the build flattens them.
   * Shapes can run past the edge of the flag. The build clips them to the viewBox.
2. If the flag is new, add a row to `data/countries.csv`, or to `data/extra-flags.csv` for a non-ISO flag.
3. Run the build and commit `metadata/codepoints.json`.

## Design notes

* **Proportions:** every flag is redrawn to fill 3:2. Nepal keeps its true shape, centred on a transparent background.
* **Emblems and coats of arms** are simplified flat-colour drawings that stay readable at 16–24 px. They are not heraldically exact.
* **Territories without a flag of their own** use the parent's flag:
  * French flag: GF, GP, MQ, RE, YT, BL, MF
  * Norwegian flag: BV, SJ
  * Australian flag: HM
  * Dutch flag: BQ
  * US flag: UM

  These codes share one glyph in the font, and the JSON file lists them under `sameFlagAs`.
* **Afghanistan** uses the tricolour that the UN and ISO still list. Bolivia, Costa Rica and Peru use their civil flags, which have no arms. Syria uses the current green, white and black flag with three red stars.

## License

[MIT](LICENSE) © 2026 radzap. This covers the SVG drawings, the fonts and the build script.

The flag designs themselves are generally not subject to copyright; the licence covers these particular drawings. Some countries restrict how their coat of arms or state emblem may be used (for example commercially or in an official context), and those rules apply regardless of this licence.
