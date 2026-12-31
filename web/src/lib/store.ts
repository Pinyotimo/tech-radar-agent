import { useEffect, useState } from "react";

/** Small helpers for the things kept in this browser (alerts, alert history, watchlist). */
const EVT = "tw-store-change";

export function readJson(key: string): unknown {
  try {
    return JSON.parse(localStorage.getItem(key) || "null");
  } catch {
    return null;
  }
}

export function writeJson(key: string, value: unknown) {
  try {
    if (value === null) localStorage.removeItem(key);
    else localStorage.setItem(key, JSON.stringify(value));
  } catch {
    return; // storage blocked or full: the site keeps working without saving
  }
  window.dispatchEvent(new Event(EVT));
}

/** Call `fn` when this tab or another one changes a stored value. */
export function onStoreChange(fn: () => void) {
  window.addEventListener(EVT, fn);
  window.addEventListener("storage", fn);
  return () => {
    window.removeEventListener(EVT, fn);
    window.removeEventListener("storage", fn);
  };
}

/** A stored value that stays current. `read` must be a stable function. */
export function useStored<T>(read: () => T): T {
  const [value, setValue] = useState(read);
  useEffect(() => {
    const sync = () => setValue(read());
    sync();
    return onStoreChange(sync);
  }, [read]);
  return value;
}
