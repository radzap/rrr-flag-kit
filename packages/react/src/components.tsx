import * as React from "react";
import { getFlag } from "./data";
import { FLAG_HEIGHT_EM, type FlagCode } from "./generated";

type Size = number | string;

let globalSvgBase: string | null = null;
/**
 * Load FlagBackground SVGs from a URL instead of the bundled background.css, e.g.
 * setFlagSvgBase("/flags/") or setFlagSvgBase("https://cdn.jsdelivr.net/npm/rrr-flag-kit-react@1/dist/svg/").
 * Only the flags you actually show are downloaded. Pass null to go back to background.css.
 */
export function setFlagSvgBase(url: string | null): void {
  globalSvgBase = url && !url.endsWith("/") ? url + "/" : url;
}
const css = (v: Size) => (typeof v === "number" ? `${v}px` : v);
const W_EM = +(FLAG_HEIGHT_EM * 1.5).toFixed(4);
/** CSS width for a flag of the given height. */
const widthOf = (h: Size) => (typeof h === "number" ? `${+(h * 1.5).toFixed(3)}px` : `calc(${h} * 1.5)`);
/** font-size that makes the font glyph exactly `h` tall. */
const fontSizeFor = (h: Size) => (typeof h === "number" ? `${+(h / FLAG_HEIGHT_EM).toFixed(3)}px` : `calc(${h} / ${FLAG_HEIGHT_EM})`);

interface CommonProps {
  /** Flag code, case-insensitive: "sk", "SK", "gb-eng", "eu". */
  code: FlagCode | Uppercase<FlagCode> | (string & {});
  /**
   * Flag height (width is 1.5x). Number = px, string = any CSS length ("16px", "2rem").
   * Default: about the height of a capital M of the surrounding text (0.7em), sitting on the
   * baseline, so it scales with font-size.
   */
  size?: Size;
  /**
   * Accessible name. Defaults to the country's English name.
   * Pass `title={null}` (or `aria-hidden`) for a purely decorative flag.
   */
  title?: string | null;
  /** Rendered for an unknown code. Defaults to nothing. */
  fallback?: React.ReactNode;
}

function a11y(title: string | null | undefined, name: string, hidden: unknown) {
  if (title === null || hidden === true || hidden === "true") return { "aria-hidden": true as const };
  return { role: "img", "aria-label": title ?? name, title: title ?? name };
}

export type FlagProps = CommonProps & Omit<React.HTMLAttributes<HTMLElement>, "title" | "children">;

/**
 * Flag drawn with the rrr-flag-kit colour font (its Private Use Area codepoint).
 * Requires `import "rrr-flag-kit-react/style.css"` once in your app.
 */
export const Flag = React.forwardRef<HTMLElement, FlagProps>(function Flag(
  { code, size, title, fallback = null, className, style, ...rest }, ref) {
  const flag = getFlag(code);
  if (!flag) return <>{fallback}</>;
  return (
    <i
      ref={ref}
      className={className ? `rfk ${className}` : "rfk"}
      style={size !== undefined ? { fontSize: fontSizeFor(size), ...style } : style}
      data-flag={flag.code}
      {...a11y(title, flag.name, rest["aria-hidden"])}
      {...rest}
    >
      {flag.char}
    </i>
  );
});

export type FlagBackgroundProps = CommonProps & Omit<React.HTMLAttributes<HTMLElement>, "title"> & {
  /** Element to render. Default "span" (or "div" when it has children). */
  as?: React.ElementType;
  /** "contain" keeps the whole flag visible (default for icons), "cover" fills the box (default with children). */
  fit?: "contain" | "cover";
  /** Explicit width/height. Without them an icon is 1.05em x 0.7em (or `size` based). */
  width?: Size;
  height?: Size;
  /** CSS background-position, e.g. "left" to keep a hoist-side emblem visible with fit="cover". Default "center". */
  position?: string;
  /** Per-component override of setFlagSvgBase(). */
  svgBase?: string;
};

/**
 * Flag as a CSS background image (SVG). Use it as an icon, or as a container that shows
 * the flag behind its children. Requires `import "rrr-flag-kit-react/background.css"`.
 */
export const FlagBackground = React.forwardRef<HTMLElement, FlagBackgroundProps>(function FlagBackground(
  { code, size, title, fallback = null, as, fit, width, height, position, svgBase, className, style, children, ...rest }, ref) {
  const flag = getFlag(code);
  if (!flag) return <>{fallback}</>;
  const container = children !== undefined && children !== null && children !== false;
  const Tag = (as ?? (container ? "div" : "span")) as React.ElementType;
  const cover = (fit ?? (container ? "cover" : "contain")) === "cover";
  const box: React.CSSProperties = {};
  if (size !== undefined) {
    box.height = css(size);
    box.width = widthOf(size);
  }
  if (width !== undefined) box.width = css(width);
  if (height !== undefined) box.height = css(height);
  if (container && size === undefined && width === undefined) box.width = "auto";
  if (container && size === undefined && height === undefined) box.height = "auto";
  const base = svgBase ?? globalSvgBase;
  if (base) {
    // URL mode: self-contained inline styles, background.css not needed
    Object.assign(box, {
      display: container ? undefined : "inline-block",
      verticalAlign: container ? undefined : "baseline",
      width: box.width ?? `${W_EM}em`, height: box.height ?? `${FLAG_HEIGHT_EM}em`,
      backgroundImage: `url("${base.endsWith("/") ? base : base + "/"}${flag.code}.svg")`,
      backgroundRepeat: "no-repeat", backgroundSize: cover ? "cover" : "contain", backgroundPosition: "center",
    });
  }
  if (position) box.backgroundPosition = position;
  const cls = (base ? ["rfk-bg-url", className] : ["rfk-bg", `rfk-bg-${flag.code}`, cover && "rfk-bg-cover", className])
    .filter(Boolean).join(" ");
  return (
    <Tag ref={ref} className={cls} style={{ ...box, ...style }} data-flag={flag.code}
         {...(container ? {} : a11y(title, flag.name, rest["aria-hidden"]))} {...rest}>
      {children}
    </Tag>
  );
});
