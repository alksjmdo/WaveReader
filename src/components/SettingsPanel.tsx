import { useCallback, useEffect, useState } from "react";
import { languageName } from "../lib/paper";
import {
  ARGOS_ENGINE,
  allowedTargetLanguages,
  normalizeTargetLanguage,
} from "../lib/engines";
import {
  clearDeeplKey,
  clearLlmKey,
  getSettings,
  saveSettings,
  testEngineConnection,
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
  const [deeplKeyInput, setDeeplKeyInput] = useState("");
  const [hasDeeplKey, setHasDeeplKey] = useState(false);
  const [llmBaseUrl, setLlmBaseUrl] = useState("");
  const [llmModel, setLlmModel] = useState("");
  const [llmKeyInput, setLlmKeyInput] = useState("");
  const [hasLlmKey, setHasLlmKey] = useState(false);
  const [saving, setSaving] = useState(false);
  const [testing, setTesting] = useState(false);
  const [checkingModel, setCheckingModel] = useState(false);
  const [message, setMessage] = useState<Message | null>(null);

  const isOffline = engine === ARGOS_ENGINE;
  const isLlm = engine === "llm";
  const targetLanguages = allowedTargetLanguages(engine, TARGET_LANGUAGES);

  const onEngineChange = useCallback((value: string) => {
    setEngine(value);
    setTargetLanguage((current) => normalizeTargetLanguage(value, current));
  }, []);

  useEffect(() => {
    let active = true;
    getSettings()
      .then((view) => {
        if (!active) return;
        setEngine(view.engine);
        setTargetLanguage(normalizeTargetLanguage(view.engine, view.target_language));
        setSyncScroll(view.sync_scroll);
        setHasDeeplKey(view.has_deepl_key);
        setLlmBaseUrl(view.llm_base_url);
        setLlmModel(view.llm_model);
        setHasLlmKey(view.has_llm_key);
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
        target_language: normalizeTargetLanguage(engine, targetLanguage),
        sync_scroll: syncScroll,
        deepl_key: deeplKeyInput.trim() || undefined,
        llm_base_url: llmBaseUrl.trim(),
        llm_model: llmModel.trim(),
        llm_key: llmKeyInput.trim() || undefined,
      });
      setHasDeeplKey(view.has_deepl_key);
      setHasLlmKey(view.has_llm_key);
      setLlmBaseUrl(view.llm_base_url);
      setLlmModel(view.llm_model);
      setDeeplKeyInput("");
      setLlmKeyInput("");
      setMessage({ kind: "ok", text: "设置已保存" });
    } catch (error) {
      setMessage({ kind: "error", text: errorMessage(error) });
    } finally {
      setSaving(false);
    }
  }, [
    engine,
    targetLanguage,
    syncScroll,
    deeplKeyInput,
    llmBaseUrl,
    llmModel,
    llmKeyInput,
  ]);

  const onTest = useCallback(async () => {
    setTesting(true);
    setMessage({
      kind: "info",
      text: isLlm ? "正在测试 LLM 连接…" : "正在测试 DeepL 连接…",
    });
    try {
      const result = isLlm
        ? await testEngineConnection(
            "llm",
            llmKeyInput.trim() || undefined,
            llmBaseUrl.trim() || undefined,
            llmModel.trim() || undefined,
          )
        : await testEngineConnection("deepl", deeplKeyInput.trim() || undefined);
      setMessage({ kind: result.ok ? "ok" : "error", text: result.detail });
    } catch (error) {
      setMessage({ kind: "error", text: errorMessage(error) });
    } finally {
      setTesting(false);
    }
  }, [isLlm, deeplKeyInput, llmKeyInput, llmBaseUrl, llmModel]);

  const onCheckModel = useCallback(async () => {
    setCheckingModel(true);
    setMessage({ kind: "info", text: "正在检查离线模型…" });
    try {
      const result = await testEngineConnection(ARGOS_ENGINE);
      setMessage({ kind: result.ok ? "ok" : "error", text: result.detail });
    } catch (error) {
      setMessage({ kind: "error", text: errorMessage(error) });
    } finally {
      setCheckingModel(false);
    }
  }, []);

  const onClearKey = useCallback(async () => {
    try {
      if (isLlm) {
        await clearLlmKey();
        setHasLlmKey(false);
      } else {
        await clearDeeplKey();
        setHasDeeplKey(false);
      }
      setMessage({ kind: "ok", text: "已清除已保存的密钥" });
    } catch (error) {
      setMessage({ kind: "error", text: errorMessage(error) });
    }
  }, [isLlm]);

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
              <select value={engine} onChange={(event) => onEngineChange(event.target.value)}>
                <option value="deepl">DeepL</option>
                <option value={ARGOS_ENGINE}>Argos（离线）</option>
                <option value="llm">LLM</option>
              </select>
            </label>

            {engine === "deepl" && (
              <>
                <label className="settings-field">
                  <span>DeepL 密钥</span>
                  <input
                    type="password"
                    autoComplete="off"
                    spellCheck={false}
                    value={deeplKeyInput}
                    placeholder={hasDeeplKey ? "已保存（留空则保持不变）" : "输入 DeepL API 密钥"}
                    onChange={(event) => setDeeplKeyInput(event.target.value)}
                  />
                </label>
                <div className="settings-row">
                  <span className="settings-hint">
                    {hasDeeplKey ? "密钥已安全保存在本机凭据库" : "尚未保存密钥"}
                  </span>
                  <button className="btn" onClick={onTest} disabled={testing || saving}>
                    {testing ? "测试中…" : "测试连接"}
                  </button>
                  {hasDeeplKey && (
                    <button className="btn" onClick={onClearKey} disabled={saving}>
                      清除密钥
                    </button>
                  )}
                </div>
              </>
            )}

            {isLlm && (
              <>
                <label className="settings-field">
                  <span>LLM Base URL</span>
                  <input
                    type="text"
                    autoComplete="off"
                    spellCheck={false}
                    required
                    value={llmBaseUrl}
                    placeholder="https://api.openai.com/v1"
                    onChange={(event) => setLlmBaseUrl(event.target.value)}
                  />
                </label>
                <label className="settings-field">
                  <span>LLM 模型名称</span>
                  <input
                    type="text"
                    autoComplete="off"
                    spellCheck={false}
                    required
                    value={llmModel}
                    placeholder="gpt-4o-mini"
                    onChange={(event) => setLlmModel(event.target.value)}
                  />
                </label>
                <label className="settings-field">
                  <span>LLM API 密钥</span>
                  <input
                    type="password"
                    autoComplete="off"
                    spellCheck={false}
                    value={llmKeyInput}
                    placeholder={
                      hasLlmKey
                        ? "已保存（留空则保持不变）"
                        : "输入 LLM API 密钥（本地服务可留空）"
                    }
                    onChange={(event) => setLlmKeyInput(event.target.value)}
                  />
                </label>
                <div className="settings-row">
                  <span className="settings-hint">
                    {hasLlmKey ? "密钥已安全保存在本机凭据库" : "尚未保存密钥（本地服务可留空）"}
                  </span>
                  <button className="btn" onClick={onTest} disabled={testing || saving}>
                    {testing ? "测试中…" : "测试连接"}
                  </button>
                  {hasLlmKey && (
                    <button className="btn" onClick={onClearKey} disabled={saving}>
                      清除密钥
                    </button>
                  )}
                </div>
              </>
            )}

            {isOffline && (
              <div className="settings-row">
                <span className="settings-hint">
                  离线模型随安装包提供，首次使用会自动解压到本机，无需联网。
                </span>
                <button className="btn" onClick={onCheckModel} disabled={checkingModel || saving}>
                  {checkingModel ? "检查中…" : "检查模型"}
                </button>
              </div>
            )}

            <label className="settings-field">
              <span>目标语言</span>
              <select
                value={targetLanguage}
                onChange={(event) => setTargetLanguage(event.target.value)}
              >
                {targetLanguages.map((language) => (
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

            <div className="settings-about">
              <h3>关于 / 第三方许可</h3>
              <p>
                离线翻译使用 Argos Translate 的英中模型（由 OPUS 语料训练），模型以 CC-BY
                4.0 许可分发。DeepL 译文由 DeepL SE 提供。
              </p>
              <p className="settings-link">
                Argos Translate: https://github.com/argosopentech/argos-translate
                <br />
                模型许可: https://creativecommons.org/licenses/by/4.0/
              </p>
            </div>

            <div className="settings-actions">
              <button
                className="btn primary"
                onClick={onSave}
                disabled={saving || testing || checkingModel}
              >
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
