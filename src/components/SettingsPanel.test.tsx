// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { invoke } from "@tauri-apps/api/core";
import { SettingsPanel } from "./SettingsPanel";

vi.mock("@tauri-apps/api/core", () => ({ invoke: vi.fn() }));

const invokeMock = vi.mocked(invoke);

interface SettingsFixture {
  engine: string;
  target_language: string;
  sync_scroll: boolean;
  has_deepl_key: boolean;
  llm_base_url: string;
  llm_model: string;
  has_llm_key: boolean;
}

function settingsView(overrides: Partial<SettingsFixture> = {}): SettingsFixture {
  return {
    engine: "deepl",
    target_language: "zh-CN",
    sync_scroll: true,
    has_deepl_key: false,
    llm_base_url: "",
    llm_model: "",
    has_llm_key: false,
    ...overrides,
  };
}

function mockInvoke(handler: (command: string, args?: unknown) => unknown) {
  (invokeMock as unknown as { mockImplementation: (fn: unknown) => void }).mockImplementation(
    (command: string, args?: unknown) => Promise.resolve(handler(command, args)),
  );
}

function savedInput(args: unknown): Record<string, unknown> {
  return (args as { input: Record<string, unknown> }).input;
}

beforeEach(() => {
  invokeMock.mockReset();
});

afterEach(() => {
  cleanup();
});

describe("SettingsPanel LLM settings", () => {
  it("persists LLM selection, Base URL, and model and restores them on reopen", async () => {
    let saved = settingsView();
    mockInvoke((command, args) => {
      if (command === "get_settings") return saved;
      if (command === "save_settings") {
        const input = savedInput(args);
        saved = settingsView({
          engine: String(input.engine),
          target_language: String(input.target_language),
          sync_scroll: Boolean(input.sync_scroll),
          llm_base_url: String(input.llm_base_url),
          llm_model: String(input.llm_model),
          has_llm_key: Boolean(input.llm_key),
        });
        return saved;
      }
      throw new Error(`unexpected invoke ${command}`);
    });

    const first = render(<SettingsPanel onClose={() => {}} />);
    const [engineSelect] = (await screen.findAllByRole("combobox")) as HTMLSelectElement[];
    fireEvent.change(engineSelect, { target: { value: "llm" } });
    fireEvent.change(screen.getByPlaceholderText("https://api.openai.com/v1"), {
      target: { value: "https://api.example.com/v1" },
    });
    fireEvent.change(screen.getByPlaceholderText("gpt-4o-mini"), {
      target: { value: "deepseek-chat" },
    });
    fireEvent.click(screen.getByRole("button", { name: "保存" }));

    await screen.findByText("设置已保存");
    const saveCall = invokeMock.mock.calls.find(([command]) => command === "save_settings");
    expect(saveCall?.[1]).toEqual({
      input: expect.objectContaining({
        engine: "llm",
        llm_base_url: "https://api.example.com/v1",
        llm_model: "deepseek-chat",
      }),
    });
    expect(saved.engine).toBe("llm");
    expect(saved.llm_base_url).toBe("https://api.example.com/v1");
    expect(saved.llm_model).toBe("deepseek-chat");
    first.unmount();

    render(<SettingsPanel onClose={() => {}} />);
    expect(await screen.findByDisplayValue("https://api.example.com/v1")).toBeTruthy();
    expect(screen.getByDisplayValue("deepseek-chat")).toBeTruthy();
    const [reopenedEngine] = (await screen.findAllByRole("combobox")) as HTMLSelectElement[];
    expect(reopenedEngine.value).toBe("llm");
  });

  it("keeps all nine target languages selectable with LLM", async () => {
    mockInvoke(() =>
      settingsView({
        engine: "llm",
        target_language: "ja",
        llm_base_url: "https://api.example.com/v1",
        llm_model: "gpt-4o-mini",
      }),
    );

    render(<SettingsPanel onClose={() => {}} />);
    await screen.findByDisplayValue("https://api.example.com/v1");
    const [, languageSelect] = screen.getAllByRole("combobox") as HTMLSelectElement[];
    expect(Array.from(languageSelect.options).map((option) => option.value)).toEqual([
      "zh-CN",
      "zh-TW",
      "en",
      "ja",
      "ko",
      "fr",
      "de",
      "es",
      "ru",
    ]);
    expect(languageSelect.value).toBe("ja");
  });

  it("omits a blank key when saving and clears the stored key on demand", async () => {
    mockInvoke((command, args) => {
      if (command === "get_settings") {
        return settingsView({
          engine: "llm",
          llm_base_url: "https://api.example.com/v1",
          llm_model: "gpt-4o-mini",
          has_llm_key: true,
        });
      }
      if (command === "save_settings") {
        const input = savedInput(args);
        return settingsView({
          engine: String(input.engine),
          target_language: String(input.target_language),
          sync_scroll: Boolean(input.sync_scroll),
          llm_base_url: String(input.llm_base_url),
          llm_model: String(input.llm_model),
          has_llm_key: true,
        });
      }
      if (command === "clear_llm_key") return undefined;
      throw new Error(`unexpected invoke ${command}`);
    });

    render(<SettingsPanel onClose={() => {}} />);
    const keyInput = await screen.findByPlaceholderText("已保存（留空则保持不变）");
    expect(keyInput.getAttribute("type")).toBe("password");

    fireEvent.click(screen.getByRole("button", { name: "保存" }));
    await screen.findByText("设置已保存");
    const saveCall = invokeMock.mock.calls.find(([command]) => command === "save_settings");
    const input = savedInput(saveCall?.[1]);
    expect(input.llm_key).toBeUndefined();
    expect(input.llm_base_url).toBe("https://api.example.com/v1");

    fireEvent.click(screen.getByRole("button", { name: "清除密钥" }));
    await screen.findByText("已清除已保存的密钥");
    expect(invokeMock).toHaveBeenCalledWith("clear_llm_key");
    expect(screen.queryByRole("button", { name: "清除密钥" })).toBeNull();
    expect(screen.getByText("尚未保存密钥（本地服务可留空）")).toBeTruthy();
  });

  it("tests connection with unsaved Base URL, model, and key values", async () => {
    mockInvoke((command) => {
      if (command === "get_settings") {
        return settingsView({
          engine: "llm",
          llm_base_url: "https://saved.example/v1",
          llm_model: "saved-model",
          has_llm_key: true,
        });
      }
      if (command === "test_engine_connection") {
        return { ok: false, detail: "LLM API 密钥无效或无权限，请检查后重试" };
      }
      throw new Error(`unexpected invoke ${command}`);
    });

    render(<SettingsPanel onClose={() => {}} />);
    const baseUrlInput = await screen.findByDisplayValue("https://saved.example/v1");
    fireEvent.change(baseUrlInput, { target: { value: "https://form.example/v1" } });
    fireEvent.change(screen.getByDisplayValue("saved-model"), {
      target: { value: "form-model" },
    });
    fireEvent.change(screen.getByPlaceholderText("已保存（留空则保持不变）"), {
      target: { value: "sk-form" },
    });
    fireEvent.click(screen.getByRole("button", { name: "测试连接" }));

    await waitFor(() => {
      expect(invokeMock).toHaveBeenCalledWith("test_engine_connection", {
        engine: "llm",
        key: "sk-form",
        baseUrl: "https://form.example/v1",
        model: "form-model",
      });
    });
    await screen.findByText("LLM API 密钥无效或无权限，请检查后重试");
  });

  it("keeps DeepL connection testing working with a typed key", async () => {
    mockInvoke((command) => {
      if (command === "get_settings") {
        return settingsView({ engine: "deepl", has_deepl_key: true });
      }
      if (command === "test_engine_connection") {
        return { ok: true, detail: "连接成功：已用 1 / 100 字符" };
      }
      throw new Error(`unexpected invoke ${command}`);
    });

    render(<SettingsPanel onClose={() => {}} />);
    const keyInput = await screen.findByPlaceholderText("已保存（留空则保持不变）");
    fireEvent.change(keyInput, { target: { value: "deepl-key" } });
    fireEvent.click(screen.getByRole("button", { name: "测试连接" }));

    await waitFor(() => {
      expect(invokeMock).toHaveBeenCalledWith("test_engine_connection", {
        engine: "deepl",
        key: "deepl-key",
        baseUrl: null,
        model: null,
      });
    });
    await screen.findByText("连接成功：已用 1 / 100 字符");
  });
});
