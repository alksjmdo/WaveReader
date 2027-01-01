import { invoke } from "@tauri-apps/api/core";

export interface PaperPageInfo {
  page_index: number;
  text_block_count: number;
}

export interface PaperInfo {
  page_count: number;
  text_extractable: boolean;
  source_language: string;
  pages: PaperPageInfo[];
}

export function openPaper(path: string): Promise<PaperInfo> {
  return invoke<PaperInfo>("open_paper", { path });
}

export function pickPdfs(): Promise<string[]> {
  return invoke<string[]>("pick_pdfs");
}

export function totalTextBlocks(info: PaperInfo): number {
  return info.pages.reduce((sum, page) => sum + page.text_block_count, 0);
}

const LANGUAGE_NAMES: Record<string, string> = {
  en: "英文",
  zh: "中文",
  "zh-cn": "中文",
  "zh-tw": "繁体中文",
  ja: "日文",
  ko: "韩文",
  fr: "法文",
  de: "德文",
  es: "西班牙文",
  ru: "俄文",
};

export function languageName(code: string): string {
  return LANGUAGE_NAMES[code.toLowerCase()] ?? code;
}
