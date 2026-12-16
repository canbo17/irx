// Copyright (c) 2026 Ali Can Bakir. All rights reserved. Proprietary; see LICENSE.
/** Settings memory for this page load only: switching tabs and views keeps every knob, a page
 *  refresh starts again from the defaults (by design: no localStorage for parameters). */
const store = new Map<string, string>();
export const mem = {
  getItem: (k: string): string | null => store.get(k) ?? null,
  setItem: (k: string, v: string): void => { store.set(k, v); },
  removeItem: (k: string): void => { store.delete(k); },
};
