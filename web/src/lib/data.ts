import { useEffect, useState } from "react";
import type { Archive, Edition } from "./types";

// Data lives next to the app: data/archive.json and data/days/YYYY-MM-DD.json.
const cache = new Map<string, Promise<unknown>>();

function load<T>(path: string): Promise<T> {
  if (!cache.has(path)) {
    cache.set(
      path,
      fetch(path, { cache: "no-cache" }).then((r) => {
        if (!r.ok) throw new Error(`${r.status} ${r.statusText}`);
        return r.json();
      }),
    );
  }
  return cache.get(path) as Promise<T>;
}

export type State<T> = { data?: T; error?: string; loading: boolean };

export function useJson<T>(path: string | null): State<T> {
  const [state, setState] = useState<State<T>>({ loading: !!path });
  useEffect(() => {
    if (!path) return;
    let live = true;
    setState({ loading: true });
    load<T>(path)
      .then((data) => live && setState({ data, loading: false }))
      .catch((e: Error) => {
        cache.delete(path);
        if (live) setState({ error: e.message, loading: false });
      });
    return () => {
      live = false;
    };
  }, [path]);
  return state;
}

export const useArchive = () => useJson<Archive>("data/archive.json");
export const useEdition = (date: string | null) => useJson<Edition>(date ? `data/days/${date}.json` : null);
