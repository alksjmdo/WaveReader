import { describe, expect, it } from "vitest";
import { offsetForPosition, pageAtOffset, type PageSlot } from "./scrollSync";

const pages: PageSlot[] = [
  { offset: 0, height: 100 },
  { offset: 120, height: 200 },
  { offset: 340, height: 100 },
];

describe("pageAtOffset", () => {
  it("reports page 1 at the top", () => {
    expect(pageAtOffset(pages, 0, 0)).toEqual({ page: 1, fraction: 0 });
  });

  it("reports a fraction within the current page", () => {
    expect(pageAtOffset(pages, 50, 0)).toEqual({ page: 1, fraction: 0.5 });
  });

  it("moves into the next page once its top passes the line", () => {
    expect(pageAtOffset(pages, 150, 0)).toEqual({ page: 2, fraction: 0.15 });
  });

  it("applies the viewport line offset", () => {
    expect(pageAtOffset(pages, 115, 8)).toEqual({ page: 2, fraction: 0.015 });
  });

  it("clamps the fraction while inside a gap between pages", () => {
    expect(pageAtOffset(pages, 110, 0)).toEqual({ page: 1, fraction: 1 });
  });

  it("falls back to page 1 when there are no pages", () => {
    expect(pageAtOffset([], 0, 8)).toEqual({ page: 1, fraction: 0 });
  });
});

describe("offsetForPosition", () => {
  it("is the inverse of pageAtOffset", () => {
    expect(offsetForPosition(pages, { page: 2, fraction: 0.15 }, 0)).toBe(150);
  });

  it("maps the end of a page to its bottom", () => {
    expect(offsetForPosition(pages, { page: 3, fraction: 1 }, 0)).toBe(440);
  });

  it("clamps the fraction to the page", () => {
    expect(offsetForPosition(pages, { page: 1, fraction: 2 }, 0)).toBe(100);
  });

  it("clamps an out-of-range page to the last page", () => {
    expect(offsetForPosition(pages, { page: 99, fraction: 0.5 }, 0)).toBe(390);
  });

  it("returns zero when there are no pages", () => {
    expect(offsetForPosition([], { page: 1, fraction: 0.5 }, 8)).toBe(0);
  });
});
