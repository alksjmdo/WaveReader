import { describe, expect, it } from "vitest";
import {
  ARGOS_ENGINE,
  allowedTargetLanguages,
  normalizeTargetLanguage,
} from "./engines";

const LANGUAGES = [
  { code: "zh-CN", label: "简体中文" },
  { code: "ja", label: "日本語" },
];

describe("offline engine language rules", () => {
  it("forces simplified Chinese for argos", () => {
    expect(normalizeTargetLanguage(ARGOS_ENGINE, "ja")).toBe("zh-CN");
    expect(allowedTargetLanguages(ARGOS_ENGINE, LANGUAGES)).toEqual([LANGUAGES[0]]);
  });

  it("leaves deepl targets untouched", () => {
    expect(normalizeTargetLanguage("deepl", "ja")).toBe("ja");
    expect(allowedTargetLanguages("deepl", LANGUAGES)).toEqual(LANGUAGES);
  });
});
