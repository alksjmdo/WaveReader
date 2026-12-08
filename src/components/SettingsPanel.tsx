import { useCallback, useEffect, useState } from "react";
import { languageName } from "../lib/paper";
import {
  clearDeeplKey,
  getSettings,
  saveSettings,
  testDeeplConnection,
} from "../lib/settings";

const TARGET_LANGUAGES = [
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

type Message = { kind: "ok" | "error" | "info"; text: string };

function errorMessage(error: unknown): string {
  if (typeof error === "string") return error;
  if (error instanceof Error) return error.message;
  return String(error);
}

interface SettingsPanelProps {
  onClose: () => void;
  sourceLanguage?: string;
}

export function SettingsPanel({ onClose, sourceLanguage }: SettingsPanelProps) {
  const [loading, setLoading] = useState(true);
  const [engine, setEngine] = useState("deepl");
  const [targetLanguage, setTargetLanguage] = useState("zh-CN");
  const [syncScroll, setSyncScroll] = useState(true);
  const [keyInput, setKeyInput] = useState("");
  const [hasKey, setHasKey] = useState(false);
  const [saving, setSaving] = useState(false);
  const [testing, setTesting] = useState(false);
  const [message, setMessage] = useState<Message | null>(null);

  useEffect(() => {
    let active = true;
    getSettings()
      .then((view) => {
        if (!active) return;
        setEngine(view.engine);
        setTargetLanguage(view.target_language);
        setSyncScroll(view.sync_scroll);
        setHasKey(view.has_deepl_key);
      })
      .catch((error) => {
        if (active) setMessage({ kind: "error", text: errorMessage(error) });
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [onClose]);

  const onSave = useCallback(async () => {
    setSaving(true);
    setMessage(null);
    try {
      const view = await saveSettings({
        engine,
        target_language: targetLanguage,
        sync_scroll: syncScroll,
        deepl_key: keyInput.trim() || undefined,
      });
      setHasKey(view.has_deepl_key);
      setKeyInput("");
      setMessage({ kind: "ok", text: "设置已保存" });
    } catch (error) {
      setMessage({ kind: "error", text: errorMessage(error) });
    } finally {
      setSaving(false);
    }
  }, [engine, targetLanguage, syncScroll, keyInput]);

  const onTest = useCallback(async () => {
    setTesting(true);
    setMessage({ kind: "info", text: "正在测试 DeepL 连接…" });
    try {
      const result = await testDeeplConnection(keyInput.trim() || undefined);
      setMessage({ kind: result.ok ? "ok" : "error", text: result.detail });
    } catch (error) {
      setMessage({ kind: "error", text: errorMessage(error) });
    } finally {
      setTesting(false);
    }
  }, [keyInput]);

  const onClearKey = useCallback(async () => {
    try {
      await clearDeeplKey();
      setHasKey(false);
      setMessage({ kind: "ok", text: "已清除已保存的密钥" });
    } catch (error) {
      setMessage({ kind: "error", text: errorMessage(error) });
    }
  }, []);

  return (
    <div className="settings-overlay" onClick={onClose}>
      <div
        className="settings-panel"
        role="dialog"
        aria-modal="true"
        aria-label="设置"
        onClick={(event) => event.stopPropagation()}
      >
        <header className="settings-header">
          <h2>设置</h2>
          <button className="banner-close" onClick={onClose} aria-label="关闭设置">
            ×
          </button>
        </header>

        {loading ? (
          <p className="settings-hint">正在读取设置…</p>
        ) : (
          <div className="settings-body">
            <label className="settings-field">
              <span>翻译引擎</span>
              <select value={engine} onChange={(event) => setEngine(event.target.value)}>
                <option value="deepl">DeepL</option>
                <option value="llm" disabled>
                  LLM（即将支持）
                </option>
              </select>
            </label>

            <label className="settings-field">
              <span>DeepL 密钥</span>
              <input
                type="password"
                autoComplete="off"
                spellCheck={false}
                value={keyInput}
                placeholder={hasKey ? "已保存（留空则保持不变）" : "输入 DeepL API 密钥"}
                onChange={(event) => setKeyInput(event.target.value)}
              />
            </label>
            <div className="settings-row">
              <span className="settings-hint">
                {hasKey ? "密钥已安全保存在本机凭据库" : "尚未保存密钥"}
              </span>
              <button className="btn" onClick={onTest} disabled={testing || saving}>
                {testing ? "测试中…" : "测试连接"}
              </button>
              {hasKey && (
                <button className="btn" onClick={onClearKey} disabled={saving}>
                  清除密钥
                </button>
              )}
            </div>

            <label className="settings-field">
              <span>目标语言</span>
              <select
                value={targetLanguage}
                onChange={(event) => setTargetLanguage(event.target.value)}
              >
                {TARGET_LANGUAGES.map((language) => (
                  <option key={language.code} value={language.code}>
                    {language.label}
                  </option>
                ))}
              </select>
            </label>

            <label className="settings-field settings-checkbox">
              <input
                type="checkbox"
                checked={syncScroll}
                onChange={(event) => setSyncScroll(event.target.checked)}
              />
              <span>对比视图同步滚动</span>
            </label>

            <label className="settings-field">
              <span>源语言（自动检测）</span>
              <span className="settings-readonly">
                {sourceLanguage ? languageName(sourceLanguage) : "打开论文后自动检测"}
              </span>
            </label>

            {message && <div className={"settings-message " + message.kind}>{message.text}</div>}

            <div className="settings-actions">
              <button className="btn primary" onClick={onSave} disabled={saving || testing}>
                {saving ? "保存中…" : "保存"}
              </button>
              <button className="btn" onClick={onClose}>
                关闭
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
