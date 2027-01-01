import { describe, expect, it } from "vitest";
import {
  ARGOS_ENGINE,
  allowedTargetLanguages,
  normalizeTargetLanguage,
} from "./engines";

const LANGUAGES = [
  { code: "zh-CN", label: "简体中文" },
  { code: "zh-TW", label: "繁體中文" },
  { code: "en", label: "English" },
  { code: "ja", label: "日本語" },
  { code: "ko", label: "한국어" },
  { code: "fr", label: "Français" },
  { code: "de", label: "Deutsch" },
  { code: "es", label: "Español" },
  { code: "ru", label: "Русский" },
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

  it("keeps all nine target languages available for llm", () => {
    expect(allowedTargetLanguages("llm", LANGUAGES)).toEqual(LANGUAGES);
    expect(allowedTargetLanguages("llm", LANGUAGES)).toHaveLength(9);
    for (const language of LANGUAGES) {
      expect(normalizeTargetLanguage("llm", language.code)).toBe(language.code);
    }
  });
});
