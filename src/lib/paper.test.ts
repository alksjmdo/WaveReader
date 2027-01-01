import { beforeEach, describe, expect, it, vi } from "vitest";
import { invoke } from "@tauri-apps/api/core";
import { pickPdfs } from "./paper";

vi.mock("@tauri-apps/api/core", () => ({ invoke: vi.fn() }));

const invokeMock = vi.mocked(invoke);

beforeEach(() => {
  invokeMock.mockReset();
});

describe("pickPdfs", () => {
  it("invokes pick_pdfs and returns the selected paths in order", async () => {
    const selected = ["C:/papers/first.pdf", "C:/papers/第二篇 论文.pdf"];
    invokeMock.mockResolvedValueOnce(selected);

    const result = await pickPdfs();

    expect(invokeMock).toHaveBeenCalledWith("pick_pdfs");
    expect(result).toEqual(selected);
  });

  it("returns an empty array when the picker is cancelled", async () => {
    invokeMock.mockResolvedValueOnce([]);

    const result = await pickPdfs();

    expect(invokeMock).toHaveBeenCalledWith("pick_pdfs");
    expect(result).toEqual([]);
  });
});
