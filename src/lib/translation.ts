import { invoke } from "@tauri-apps/api/core";

export interface BlockFailure {
  page_index: number;
  text: string;
  error: string;
}

export interface TranslationResult {
  translated_path: string | null;
  page_count: number;
  total_blocks: number;
  translated_blocks: number;
  cached_blocks: number;
  clipped_blocks: number;
  failures: BlockFailure[];
  complete: boolean;
}

export interface TranslationProgress {
  done: number;
  total: number;
  message: string;
}

export interface CacheStatus {
  cached: boolean;
  translated_path: string | null;
  needs_rebuild: boolean;
}

export function translationStatus(path: string): Promise<CacheStatus> {
  return invoke<CacheStatus>("translated_cache_status", { path });
}

export function generateTranslation(
  path: string,
  sourceLanguage?: string,
): Promise<TranslationResult> {
  return invoke<TranslationResult>("generate_translation", {
    path,
    source: sourceLanguage ?? null,
  });
}
