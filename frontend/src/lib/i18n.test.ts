import { describe, expect, it } from "vitest";

import { DICTIONARY, JOB_FIT_PRESETS, PROJECT_PRESETS, PROJECTS } from "./i18n";

describe("i18n dictionary and portfolio copy guardrails", () => {
  it("maintains strict PT-BR and EN key parity", () => {
    expect(Object.keys(DICTIONARY["pt-BR"])).toEqual(Object.keys(DICTIONARY.en));
    expect(Object.keys(DICTIONARY["pt-BR"].modal)).toEqual(Object.keys(DICTIONARY.en.modal));
    expect(Object.keys(DICTIONARY["pt-BR"].contact)).toEqual(Object.keys(DICTIONARY.en.contact));
    expect(DICTIONARY["pt-BR"].modal.opts).toHaveLength(5);
    expect(DICTIONARY.en.modal.opts).toHaveLength(5);
  });

  it("excludes rejected V1 marketing slogans and jargon", () => {
    const serialized = JSON.stringify(DICTIONARY).toLowerCase();
    expect(serialized).not.toContain("meta-case");
    expect(serialized).not.toContain("meta case");
    expect(serialized).not.toContain("provados ao vivo");
    expect(serialized).not.toContain("já com contexto");
  });

  it("defines the 4 flagship projects and honest gap presets", () => {
    expect(PROJECTS.map((p) => p.slug)).toEqual(["g30", "epigene", "primo", "obruno"]);
    expect(JOB_FIT_PRESETS["pt-BR"].some((p) => p.id === "job_java_gap")).toBe(true);
    expect(PROJECT_PRESETS["pt-BR"].some((p) => p.id === "proj_refine")).toBe(true);
  });
});
