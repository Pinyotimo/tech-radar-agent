import { useCallback, useMemo } from "react";
import { useArchive } from "./data";
import { readJson, useStored, writeJson } from "./store";

/**
 * The visitor's own watchlist, kept in this browser. Until they change it, it follows the site's
 * default list (the counters the newest edition works out signals for).
 */
const KEY = "tw-watch";

function readOwn(): string | null {
  const v = readJson(KEY);
  // A string, so an unchanged list compares equal between reads.
  return Array.isArray(v) ? JSON.stringify(v.filter((s) => typeof s === "string")) : null;
}

export function useWatchlist() {
  const { data } = useArchive();
  const defaults = useMemo(() => (data?.editions[data.editions.length - 1]?.counters ?? []).map((c) => c.sym), [data]);
  const own = useStored(readOwn);
  const syms = useMemo<string[]>(() => (own === null ? defaults : JSON.parse(own)), [own, defaults]);
  const has = useCallback((sym: string) => syms.includes(sym), [syms]);
  const toggle = useCallback((sym: string) => {
    writeJson(KEY, syms.includes(sym) ? syms.filter((s) => s !== sym) : [...syms, sym]);
  }, [syms]);
  const reset = useCallback(() => writeJson(KEY, null), []);
  return { syms, has, toggle, reset, custom: own !== null };
}
