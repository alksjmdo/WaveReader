import { invoke } from "@tauri-apps/api/core";

export interface SettingsView {
  engine: string;
  target_language: string;
  sync_scroll: boolean;
  has_deepl_key: boolean;
  llm_base_url: string;
  llm_model: string;
  has_llm_key: boolean;
}

export interface ConnectionResult {
  ok: boolean;
  detail: string;
}

export interface SaveSettingsInput {
  engine: string;
  target_language: string;
  sync_scroll: boolean;
  deepl_key?: string;
  llm_base_url?: string;
  llm_model?: string;
  llm_key?: string;
}

export function getSettings(): Promise<SettingsView> {
  return invoke<SettingsView>("get_settings");
}

export function saveSettings(input: SaveSettingsInput): Promise<SettingsView> {
  return invoke<SettingsView>("save_settings", { input });
}

export function clearDeeplKey(): Promise<void> {
  return invoke<void>("clear_deepl_key");
}

export function clearLlmKey(): Promise<void> {
  return invoke<void>("clear_llm_key");
}

export function testEngineConnection(
  engine: string,
  key?: string,
  baseUrl?: string,
  model?: string,
): Promise<ConnectionResult> {
  return invoke<ConnectionResult>("test_engine_connection", {
    engine,
    key: key && key.trim() ? key.trim() : null,
    baseUrl: baseUrl && baseUrl.trim() ? baseUrl.trim() : null,
    model: model && model.trim() ? model.trim() : null,
  });
}
