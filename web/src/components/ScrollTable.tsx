import type { ReactNode } from "react";
import { ChevronsLeftRight } from "lucide-react";
import { cn } from "@/lib/utils";
import { useOverflow } from "@/hooks/useOverflow";

/**
 * Wide tables on small screens: scrolls sideways with the first column pinned,
 * shadows on the edges that still hide columns, and a one-line swipe hint.
 */
export default function ScrollTable({ children, card = true, className }: { children: ReactNode; card?: boolean; className?: string }) {
  const { ref, left, right } = useOverflow<HTMLDivElement>();
  return (
    <div className={cn(card && "card", "relative min-w-0 overflow-hidden", className)}>
      <div ref={ref} className="scroll-x overscroll-x-contain" tabIndex={0} role="region" aria-label="Table, scrolls sideways">
        {children}
      </div>
      <div aria-hidden className={cn("pointer-events-none absolute inset-y-0 left-0 w-6 bg-gradient-to-r from-black/10 to-transparent transition-opacity dark:from-black/40", left ? "opacity-100" : "opacity-0")} />
      <div aria-hidden className={cn("pointer-events-none absolute inset-y-0 right-0 w-8 bg-gradient-to-l from-black/10 to-transparent transition-opacity dark:from-black/40", right ? "opacity-100" : "opacity-0")} />
      {right && !left && (
        <span className="pointer-events-none absolute bottom-1.5 right-2 inline-flex items-center gap-1 rounded-full bg-surface-2/95 px-2 py-0.5 text-[10.5px] font-semibold text-muted shadow md:hidden">
          <ChevronsLeftRight className="size-3" />Swipe for more
        </span>
      )}
    </div>
  );
}
