import { useEffect, useRef, useState } from "react";
import { Check, Monitor, Moon, Palette, Sun } from "lucide-react";
import { FAMILIES, MODES } from "../lib/themes";
import { useThemeCtx } from "../lib/ThemeContext";

const MODE_ICON = { light: Sun, dark: Moon, system: Monitor };

export default function ThemePicker() {
  const { family, mode, dark, setFamily, setMode } = useThemeCtx();
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const away = (e: MouseEvent) => !box.current?.contains(e.target as Node) && setOpen(false);
    const esc = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    document.addEventListener("mousedown", away);
    document.addEventListener("keydown", esc);
    return () => {
      document.removeEventListener("mousedown", away);
      document.removeEventListener("keydown", esc);
    };
  }, [open]);
  const ModeIcon = MODE_ICON[mode];
  return (
    <div ref={box} className="relative">
      <button onClick={() => setOpen((o) => !o)} aria-haspopup="dialog" aria-expanded={open}
        aria-label={`Theme: ${family.name}, ${mode} mode. Change theme`}
        className="inline-flex min-h-10 items-center gap-2 rounded-lg border border-white/15 bg-white/10 px-3 text-sm font-semibold hover:bg-white/20">
        <Palette className="size-4" /><span className="hidden sm:inline">{family.name}</span><ModeIcon className="size-3.5 opacity-80" />
      </button>
      {open && (
        <div role="dialog" aria-label="Theme" className="absolute right-0 top-12 z-50 w-[min(20rem,calc(100vw-2rem))] rounded-2xl border border-line bg-surface p-2 text-ink shadow-2xl">
          <div className="grid grid-cols-3 gap-1 rounded-xl bg-surface-2 p-1" role="radiogroup" aria-label="Mode">
            {MODES.map(({ id, label }) => {
              const I = MODE_ICON[id];
              return (
                <button key={id} role="radio" aria-checked={mode === id} onClick={() => setMode(id)}
                  className={`flex min-h-9 items-center justify-center gap-1.5 rounded-lg text-[13px] font-semibold ${mode === id ? "bg-surface text-ink shadow" : "text-muted hover:text-ink"}`}>
                  <I className="size-3.5" />{label}
                </button>
              );
            })}
          </div>
          {mode === "system" && <p className="px-1.5 pt-1.5 text-[11.5px] text-muted">Following your device: {dark ? "dark" : "light"} right now.</p>}
          <ul role="radiogroup" aria-label="Finance theme" className="mt-1.5">
            {FAMILIES.map((f) => {
              const sw = dark ? f.dark : f.light;
              return (
                <li key={f.id}>
                  <button role="radio" aria-checked={f.id === family.id} onClick={() => setFamily(f.id)}
                    className={`flex w-full items-center gap-3 rounded-xl px-2.5 py-2 text-left hover:bg-surface-2 ${f.id === family.id ? "bg-surface-2" : ""}`}>
                    <span className="flex h-8 w-12 flex-none overflow-hidden rounded-md border border-line">
                      {sw.map((c) => <i key={c} className="block flex-1" style={{ background: c }} />)}
                    </span>
                    <span className="min-w-0 flex-1">
                      <b className="block text-sm">{f.name}</b>
                      <span className="block truncate text-xs text-muted">{f.note}</span>
                    </span>
                    {f.id === family.id && <Check className="size-4 flex-none text-accent" />}
                  </button>
                </li>
              );
            })}
          </ul>
        </div>
      )}
    </div>
  );
}
