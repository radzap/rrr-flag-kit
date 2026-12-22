# rrr-flag-kit-react

React components for **rrr-flag-kit**: 255 colour country flags at 3:2. The set covers all ISO 3166-1 codes, plus the EU, the UN, Kosovo, England, Scotland and Wales.

You can draw a flag in two ways:

* **`<Flag>`** draws the flag from a colour icon font. The font is a single 28 KB WOFF2 containing every flag, and each flag has a fixed private codepoint.
* **`<FlagBackground>`** shows the flag's SVG as a CSS background, either as an icon or as a container with content on top of the flag.

It also includes flag metadata, a typed `FlagCode` union, and a CSS polyfill that makes flag emoji (🇸🇰) render in Chrome and Edge on Windows.

```sh
npm install rrr-flag-kit-react
```

## Font icons

```tsx
import { Flag } from "rrr-flag-kit-react";
import "rrr-flag-kit-react/style.css";          // once, e.g. in main.tsx

<Flag code="sk" />                 // as tall as a capital M (0.7em), on the baseline
<Flag code="DE" size={32} />       // 32 px tall, 48 px wide (case-insensitive code)
<Flag code="gb-sct" size="2rem" />
<Flag code="fr" title={null} />    // decorative: aria-hidden
<Flag code={userInput} fallback="🏳️" />
```

This renders `<i class="rfk" role="img" aria-label="Slovakia">`, containing the flag's private-use character.

### Size

Both components draw the flag the same size by default: **0.7em tall** (about the height of a capital M in typical fonts), **1.05em wide**, sitting on the text baseline. That means it follows the surrounding `font-size`. The `size` prop always sets the flag's height, in either component. `FLAG_HEIGHT_EM` (0.7) is exported if you need the ratio.

## SVG backgrounds

```tsx
import { FlagBackground } from "rrr-flag-kit-react";
import "rrr-flag-kit-react/background.css";

<FlagBackground code="sk" />                    // icon, 1.05em x 0.7em, same as <Flag>
<FlagBackground code="jp" size={40} />          // 60 x 40 px

// container: the flag fills the box behind the children ("cover" by default)
<FlagBackground code="sk" height={120} position="left" style={{ borderRadius: 8 }}>
  <h2>Slovensko</h2>
</FlagBackground>
```

| Prop | Default | Meaning |
| --- | --- | --- |
| `as` | `span`, or `div` when it has children | Element to render |
| `fit` | `contain`, or `cover` when it has children | Background size |
| `position` | `center` | Background position. Use `left` to keep hoist-side emblems visible. |
| `width`, `height`, `size` | `1.05em` × `0.7em` | Box size. `size` sets the height and makes the width 1.5 × that. |

### Loading only the flags you use

`background.css` references all 255 SVGs. Some bundlers inline small files, and Vite does, so the CSS file grows to about 220 KB (41 KB gzipped). To load only the flags you actually show, serve the SVGs from a URL and skip `background.css`:

```ts
import { setFlagSvgBase } from "rrr-flag-kit-react";

setFlagSvgBase("https://cdn.jsdelivr.net/npm/rrr-flag-kit-react@1/dist/svg/");
// or copy node_modules/rrr-flag-kit-react/dist/svg to your public folder:
setFlagSvgBase("/flags/");
```

You can also set it on a single component with the `svgBase` prop.

## Flag emoji on Windows

```ts
import "rrr-flag-kit-react/emoji.css";
```

Then use `font-family: "rrr-flag-kit Emoji", <your fonts>`, or put `className="rfk-emoji"` on an element. Only flag emoji are affected; other emoji and text keep their fonts.

## Data

```ts
import { getFlag, getFlags, findFlag, flagCodes, flagEmoji, isFlagCode, type FlagCode } from "rrr-flag-kit-react";

getFlag("sk");
// { code: "sk", name: "Slovakia", localName: "Slovensko", codepoint: 0xE0CA, char: "\uE0CA",
//   emoji: "🇸🇰", iso3166: true, alpha3: "SVK", numeric: 703, isEuVat: true, sameFlagAs: [] }
findFlag("SVK"); findFlag(703);   // by alpha-3 or numeric code
flagEmoji("gb-wls");              // 🏴󠁧󠁢󠁷󠁬󠁳󠁿
```

The package also ships the raw files, which are useful outside React:

* `rrr-flag-kit-react/svg/<code>.svg`
* `rrr-flag-kit-react/fonts/rrr-flag-kit.woff2`
* `rrr-flag-kit-react/fonts/rrr-flag-kit.ttf`
* `rrr-flag-kit-react/flags.json`

## Compatibility

* React 17, 18 and 19, in both ESM and CommonJS, with TypeScript types.
* The components contain no hooks or browser APIs, so they are safe in server rendering and React Server Components.
* The colour font (COLRv0) works in all current browsers.

## License

MIT © 2026 radzap
