import { useLayoutEffect, useRef, type ReactNode } from "react";
import { ChevronsLeftRight } from "lucide-react";
import { cn } from "@/lib/utils";
import { useOverflow } from "@/hooks/useOverflow";

/**
 * Tables that read well at every width.
 * - Phones (under 640px), stack=true: each row becomes a small card, each cell a
 *   "label · value" line, using the column headings. No sideways scrolling.
 * - Wider screens, or stack=false: a normal table that scrolls sideways if it must,
 *   with the first column pinned and shadows on the edges that still hide columns.
 */
export default function ScrollTable({ children, card = true, stack = true, className }: { children: ReactNode; card?: boolean; stack?: boolean; className?: string }) {
  const { ref, left, right } = useOverflow<HTMLDivElement>();
  const box = useRef<HTMLDivElement>(null);
  // Copy each column heading onto its cells (data-label) so stacked rows can show it. Runs after every render.
  useLayoutEffect(() => {
    if (!stack || !box.current) return;
    box.current.querySelectorAll("table").forEach((t) => {
      const heads = Array.from(t.querySelectorAll("thead th")).map((th) => th.textContent?.trim() ?? "");
      t.querySelectorAll("tbody tr").forEach((tr) => {
        let col = 0;
        Array.from(tr.children).forEach((cell) => {
          const span = (cell as HTMLTableCellElement).colSpan || 1;
          if (span === 1 && heads[col]) cell.setAttribute("data-label", heads[col]);
          else cell.removeAttribute("data-label");
          col += span;
        });
      });
    });
  });
  return (
    <div ref={box} className={cn(card && "card", stack && "stack-sm", "relative min-w-0 overflow-hidden", className)}>
      <div ref={ref} className="scroll-x overscroll-x-contain" tabIndex={0} role="region" aria-label="Table">
        {children}
      </div>
      <div aria-hidden className={cn("pointer-events-none absolute inset-y-0 left-0 w-6 bg-gradient-to-r from-black/10 to-transparent transition-opacity dark:from-black/40", stack && "max-sm:hidden", left ? "opacity-100" : "opacity-0")} />
      <div aria-hidden className={cn("pointer-events-none absolute inset-y-0 right-0 w-8 bg-gradient-to-l from-black/10 to-transparent transition-opacity dark:from-black/40", stack && "max-sm:hidden", right ? "opacity-100" : "opacity-0")} />
      {right && !left && !stack && (
        <span className="pointer-events-none absolute bottom-1.5 right-2 inline-flex items-center gap-1 rounded-full bg-surface-2/95 px-2 py-0.5 text-[10.5px] font-semibold text-muted shadow md:hidden">
          <ChevronsLeftRight className="size-3" />Swipe for more
        </span>
      )}
    </div>
  );
}
