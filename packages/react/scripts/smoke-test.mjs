// Renders the built package with react-dom/server and checks the output and the shipped assets.
import { createElement as h } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { existsSync, readFileSync } from "node:fs";
import { createRequire } from "node:module";
import assert from "node:assert/strict";
import * as esm from "../dist/index.js";

const cjs = createRequire(import.meta.url)("../dist/index.cjs");
const { Flag, FlagBackground, getFlag, findFlag, flagEmoji, flagCodes } = esm;
const dist = new URL("../dist/", import.meta.url);

assert.equal(typeof cjs.Flag, "object", "CJS build exports Flag");
assert.equal(flagCodes.length, 255);
assert.equal(esm.FLAG_HEIGHT_EM, 0.7);
assert.match(renderToStaticMarkup(h(Flag, { code: "sk", size: "1rem" })), /font-size:calc\(1rem \/ 0\.7\)/);
assert.match(renderToStaticMarkup(h(FlagBackground, { code: "sk", size: 20 })), /height:20px;width:30px/);
assert.equal(getFlag("SK").codepoint, 0xe0ca);
assert.equal(getFlag("sk").char, "\uE0CA");
assert.equal(getFlag("gb_eng").code, "gb-eng");
assert.equal(getFlag("zz"), null);
assert.equal(findFlag("SVK").code, "sk");
assert.equal(findFlag(703).code, "sk");
assert.equal(flagEmoji("sk"), "🇸🇰");
assert.deepEqual(getFlag("mf").sameFlagAs.includes("fr"), true);

let html = renderToStaticMarkup(h(Flag, { code: "sk", size: 24 }));
assert.equal(html, '<i class="rfk" style="font-size:34.286px" data-flag="sk" role="img" aria-label="Slovakia" title="Slovakia">\uE0CA</i>');
html = renderToStaticMarkup(h(Flag, { code: "de", title: null, className: "x" }));
assert.match(html, /^<i class="rfk x" data-flag="de" aria-hidden="true">.<\/i>$/u);
assert.equal(renderToStaticMarkup(h(Flag, { code: "nope", fallback: "?" })), "?");

html = renderToStaticMarkup(h(FlagBackground, { code: "cz", size: "2rem" }));
assert.equal(html, '<span class="rfk-bg rfk-bg-cz" style="height:2rem;width:calc(2rem * 1.5)" data-flag="cz" role="img" aria-label="Czechia" title="Czechia"></span>');
html = renderToStaticMarkup(h(FlagBackground, { code: "eu", height: 120 }, h("b", null, "Hi")));
assert.equal(html, '<div class="rfk-bg rfk-bg-eu rfk-bg-cover" style="height:120px;width:auto" data-flag="eu"><b>Hi</b></div>');

html = renderToStaticMarkup(h(FlagBackground, { code: "sk", svgBase: "/flags", position: "left" }));
assert.equal(html, '<span class="rfk-bg-url" style="display:inline-block;vertical-align:baseline;width:1.05em;height:0.7em;background-image:url(&quot;/flags/sk.svg&quot;);background-repeat:no-repeat;background-size:contain;background-position:left" data-flag="sk" role="img" aria-label="Slovakia" title="Slovakia"></span>');
esm.setFlagSvgBase("https://cdn.example/svg");
assert.match(renderToStaticMarkup(h(FlagBackground, { code: "fr" })), /url\(&quot;https:\/\/cdn\.example\/svg\/fr\.svg&quot;\)/);
esm.setFlagSvgBase(null);
assert.match(renderToStaticMarkup(h(FlagBackground, { code: "fr" })), /class="rfk-bg rfk-bg-fr"/);

for (const f of ["style.css", "background.css", "emoji.css", "flags.json", "fonts/rrr-flag-kit.woff2", "fonts/rrr-flag-kit.ttf", "svg/sk.svg", "svg/gb-wls.svg", "index.d.ts", "index.d.cts"]) {
  assert.ok(existsSync(new URL(f, dist)), `dist/${f} exists`);
}
const bg = readFileSync(new URL("background.css", dist), "utf8");
for (const c of flagCodes) {
  assert.ok(bg.includes(`.rfk-bg-${c} {`), `background.css has ${c}`);
  assert.ok(existsSync(new URL(`svg/${c}.svg`, dist)), `svg/${c}.svg`);
}
console.log("smoke test passed");
