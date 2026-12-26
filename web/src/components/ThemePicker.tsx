import { Check, Monitor, Moon, Palette, Sun } from "lucide-react";
import { motion } from "motion/react";
import { FAMILIES, MODES } from "../lib/themes";
import { useThemeCtx } from "../lib/ThemeContext";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

const MODE_ICON = { light: Sun, dark: Moon, system: Monitor };

export default function ThemePicker() {
  const { family, mode } = useThemeCtx();
  const ModeIcon = MODE_ICON[mode];
  return (
    <Popover>
      <PopoverTrigger asChild>
        <Button variant="glass" aria-label={`Theme: ${family.name}, ${mode} mode. Change theme`}>
          <Palette /><span className="hidden sm:inline">{family.name}</span>
          <motion.span key={mode} initial={{ rotate: -90, opacity: 0 }} animate={{ rotate: 0, opacity: 0.8 }} className="inline-flex"><ModeIcon className="size-3.5" /></motion.span>
        </Button>
      </PopoverTrigger>
      <PopoverContent aria-label="Theme">
        <ThemeOptions />
      </PopoverContent>
    </Popover>
  );
}

/** Mode switch plus the three finance themes; used in the header popover and the phone menu. */
export function ThemeOptions({ scope = "" }: { scope?: string }) {
  const { family, mode, dark, setFamily, setMode } = useThemeCtx();
  return (
    <>
        <div className="grid grid-cols-3 gap-1 rounded-xl bg-surface-2 p-1" role="radiogroup" aria-label="Mode">
          {MODES.map(({ id, label }) => {
            const I = MODE_ICON[id];
            return (
              <button key={id} role="radio" aria-checked={mode === id} onClick={() => setMode(id)}
                className={cn("relative flex min-h-9 items-center justify-center gap-1.5 rounded-lg text-[13px] font-semibold outline-none focus-visible:ring-2 focus-visible:ring-[var(--accent)]", mode === id ? "text-ink" : "text-muted hover:text-ink")}>
                {mode === id && <motion.span layoutId={`mode-pill${scope}`} className="absolute inset-0 rounded-lg bg-surface shadow" transition={{ type: "spring", stiffness: 450, damping: 32 }} />}
                <I className="relative size-3.5" /><span className="relative">{label}</span>
              </button>
            );
          })}
        </div>
        {mode === "system" && <p className="px-1.5 pt-1.5 text-[11.5px] text-muted">Following your device: {dark ? "dark" : "light"} right now.</p>}
        <ul role="radiogroup" aria-label="Finance theme" className="mt-1.5">
          {FAMILIES.map((f, i) => {
            const sw = dark ? f.dark : f.light;
            const on = f.id === family.id;
            return (
              <motion.li key={f.id} initial={{ opacity: 0, x: 8 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: 0.03 * i }}>
                <button role="radio" aria-checked={on} onClick={() => setFamily(f.id)}
                  className={cn("group flex w-full items-center gap-3 rounded-xl px-2.5 py-2 text-left outline-none transition-colors hover:bg-surface-2 focus-visible:ring-2 focus-visible:ring-[var(--accent)]", on && "bg-surface-2")}>
                  <span className="flex h-8 w-12 flex-none overflow-hidden rounded-md border border-line transition-transform group-hover:scale-105">
                    {sw.map((c) => <i key={c} className="block flex-1" style={{ background: c }} />)}
                  </span>
                  <span className="min-w-0 flex-1">
                    <b className="block text-sm">{f.name}</b>
                    <span className="block truncate text-xs text-muted">{f.note}</span>
                  </span>
                  {on && <motion.span initial={{ scale: 0 }} animate={{ scale: 1 }}><Check className="size-4 flex-none text-accent" /></motion.span>}
                </button>
              </motion.li>
            );
          })}
        </ul>
    </>
  );
}
