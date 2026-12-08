export const ARGOS_ENGINE = "argos";
export const ARGOS_TARGET_LANGUAGE = "zh-CN";

export function normalizeTargetLanguage(engine: string, targetLanguage: string): string {
  return engine === ARGOS_ENGINE ? ARGOS_TARGET_LANGUAGE : targetLanguage;
}

export function allowedTargetLanguages<T extends { code: string }>(
  engine: string,
  languages: T[],
): T[] {
  if (engine !== ARGOS_ENGINE) return languages;
  return languages.filter((language) => language.code === ARGOS_TARGET_LANGUAGE);
}
