import { RAW, type FlagCode } from "./generated";

export interface FlagInfo {
  /** Lower-case code, e.g. "sk", "gb-eng". */
  code: FlagCode;
  name: string;
  localName: string;
  /** Private Use Area codepoint of the flag in the font, e.g. 0xE0CA. Stable between releases. */
  codepoint: number;
  /** The character to render with the rrr-flag-kit font. */
  char: string;
  /** Unicode flag emoji, e.g. "🇸🇰" (null for none). */
  emoji: string | null;
  /** True for ISO 3166-1 entries, false for eu, un, xk, gb-eng, gb-sct, gb-wls. */
  iso3166: boolean;
  alpha3: string | null;
  numeric: number | null;
  isEuVat: boolean;
  /** Other codes that use the identical flag (e.g. "mf" for "fr"). */
  sameFlagAs: readonly string[];
}

const RI = 0x1f1e6;

/** Unicode emoji for a flag code ("sk" -> 🇸🇰, "gb-sct" -> 🏴󠁧󠁢󠁳󠁣󠁴󠁿). */
export function flagEmoji(code: string): string | null {
  const c = code.toLowerCase();
  if (/^[a-z]{2}$/.test(c)) return String.fromCodePoint(RI + c.charCodeAt(0) - 97, RI + c.charCodeAt(1) - 97);
  const m = /^([a-z]{2})-([a-z0-9]{1,3})$/.exec(c);
  if (m) {
    const tags = [...(m[1] + m[2])].map((ch) => 0xe0000 + ch.charCodeAt(0));
    return String.fromCodePoint(0x1f3f4, ...tags, 0xe007f);
  }
  return null;
}

/** Normalises "SK", "sk", "GB_ENG" etc. Returns null for an unknown code. */
export function toFlagCode(code: string): FlagCode | null {
  const c = code.trim().toLowerCase().replace(/_/g, "-");
  return c in RAW ? (c as FlagCode) : null;
}

export function isFlagCode(code: string): code is FlagCode {
  return code in RAW;
}

const cache = new Map<FlagCode, FlagInfo>();

/** Metadata for a flag, or null if the code is unknown. Accepts any letter case. */
export function getFlag(code: string): FlagInfo | null {
  const c = toFlagCode(code);
  if (!c) return null;
  let info = cache.get(c);
  if (!info) {
    const [name, localName, codepoint, iso3166, alpha3, numeric, isEuVat, sameFlagAs] = RAW[c];
    info = { code: c, name, localName, codepoint, char: String.fromCodePoint(codepoint), emoji: flagEmoji(c),
             iso3166, alpha3, numeric, isEuVat, sameFlagAs };
    cache.set(c, info);
  }
  return info;
}

/** All flag codes, ISO first (CSV order) then the extra flags. */
export const flagCodes = Object.keys(RAW) as FlagCode[];

/** Metadata of every flag. */
export function getFlags(): FlagInfo[] {
  return flagCodes.map((c) => getFlag(c)!);
}

/** Look a flag up by ISO 3166-1 alpha-3 code ("SVK") or numeric code (703). */
export function findFlag(alpha3OrNumeric: string | number): FlagInfo | null {
  const key = typeof alpha3OrNumeric === "number" ? alpha3OrNumeric : alpha3OrNumeric.toUpperCase();
  for (const c of flagCodes) {
    const r = RAW[c];
    if (r[4] === key || r[5] === key) return getFlag(c);
  }
  return null;
}
