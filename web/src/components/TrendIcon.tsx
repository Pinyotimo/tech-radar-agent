import { Minus, TrendingDown, TrendingUp } from "lucide-react";
import { tone } from "@/lib/format";

/** Up, down or flat arrow for a change, from lucide. */
export function TrendIcon({ v, className = "size-3" }: { v?: number | null; className?: string }) {
  const t = tone(v);
  const I = t === "up" ? TrendingUp : t === "down" ? TrendingDown : Minus;
  return <I aria-hidden className={`flex-none ${className}`} />;
}
