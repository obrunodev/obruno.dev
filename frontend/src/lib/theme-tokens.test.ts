import fs from "fs";
import path from "path";
import { describe, expect, it } from "vitest";

function hexToHsl(hex: string): { h: number; s: number; l: number } {
  const clean = hex.replace("#", "");
  const full =
    clean.length === 3
      ? clean
          .split("")
          .map((c) => c + c)
          .join("")
      : clean;
  const r = parseInt(full.slice(0, 2), 16) / 255;
  const g = parseInt(full.slice(2, 4), 16) / 255;
  const b = parseInt(full.slice(4, 6), 16) / 255;

  const max = Math.max(r, g, b);
  const min = Math.min(r, g, b);
  const l = (max + min) / 2;
  let h = 0;
  let s = 0;

  if (max !== min) {
    const d = max - min;
    s = l > 0.5 ? d / (2 - max - min) : d / (max + min);
    switch (max) {
      case r:
        h = (g - b) / d + (g < b ? 6 : 0);
        break;
      case g:
        h = (b - r) / d + 2;
        break;
      case b:
        h = (r - g) / d + 4;
        break;
    }
    h *= 60;
  }

  return { h, s: s * 100, l: l * 100 };
}

describe("Apple monochrome Design System guardrails", () => {
  it("contains strictly ZERO saturated blue hex colors in globals.css", () => {
    const css = fs.readFileSync(
      path.resolve(__dirname, "../app/globals.css"),
      "utf-8",
    );
    const hexMatches = css.match(/#[0-9a-fA-F]{3,6}\b/g) ?? [];
    const saturatedBlues = hexMatches.filter((hex) => {
      const { h, s } = hexToHsl(hex);
      // Allow subtle cool zinc grays (s <= 15%), reject any actual blue hue (190deg..255deg, s > 15%)
      return h >= 190 && h <= 255 && s > 15;
    });
    expect(saturatedBlues).toEqual([]);
  });

  it("renders mobile modal tabs in a dedicated .m-mob-bar row to prevent header overlap", () => {
    const css = fs.readFileSync(
      path.resolve(__dirname, "../app/globals.css"),
      "utf-8",
    );
    expect(css).toContain(".m-mob-bar");
  });
});
