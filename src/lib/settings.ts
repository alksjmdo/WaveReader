import { invoke } from "@tauri-apps/api/core";

export interface SettingsView {
  engine: string;
  target_language: string;
  sync_scroll: boolean;
  has_deepl_key: boolean;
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

export function testDeeplConnection(key?: string): Promise<ConnectionResult> {
  return invoke<ConnectionResult>("test_deepl_connection", {
    key: key && key.trim() ? key.trim() : null,
  });
}
