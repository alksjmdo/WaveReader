export interface PageSlot {
  offset: number;
  height: number;
}

export interface ScrollPosition {
  page: number;
  fraction: number;
}

function clamp01(value: number): number {
  return Math.min(1, Math.max(0, value));
}

export function pageAtOffset(
  pages: PageSlot[],
  scrollTop: number,
  lineOffset = 0,
): ScrollPosition {
  if (pages.length === 0) return { page: 1, fraction: 0 };
  const viewport = scrollTop + lineOffset;
  let index = 0;
  for (let i = 0; i < pages.length; i += 1) {
    if (pages[i].offset <= viewport) index = i;
    else break;
  }
  const slot = pages[index];
  const height = slot.height > 0 ? slot.height : 1;
  return { page: index + 1, fraction: clamp01((viewport - slot.offset) / height) };
}

export function offsetForPosition(
  pages: PageSlot[],
  position: ScrollPosition,
  lineOffset = 0,
): number {
  if (pages.length === 0) return 0;
  const index = Math.min(pages.length, Math.max(1, Math.trunc(position.page))) - 1;
  const slot = pages[index];
  return slot.offset + clamp01(position.fraction) * slot.height - lineOffset;
}
