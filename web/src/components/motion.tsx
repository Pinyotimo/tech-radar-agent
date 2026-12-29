import { useEffect, useRef, type ReactNode } from "react";
import { animate, motion, useInView, useMotionValue, useReducedMotion, useTransform, type Variants } from "motion/react";
import { cn } from "@/lib/utils";

// Shared Motion building blocks. MotionConfig reducedMotion="user" (App.tsx) turns
// transforms off for people who ask their device for less motion.

export const EASE = [0.22, 1, 0.36, 1] as const;

/** Fades and lifts its children in the first time they scroll into view. */
export function Reveal({ children, className, delay = 0, y = 14 }: { children: ReactNode; className?: string; delay?: number; y?: number }) {
  return (
    <motion.div
      className={className}
      initial={{ opacity: 0, y }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true, margin: "0px 0px -40px 0px" }}
      transition={{ duration: 0.5, ease: EASE, delay }}
    >
      {children}
    </motion.div>
  );
}

const group: Variants = { hidden: {}, show: { transition: { staggerChildren: 0.06, delayChildren: 0.04 } } };
const item: Variants = { hidden: { opacity: 0, y: 12, scale: 0.98 }, show: { opacity: 1, y: 0, scale: 1, transition: { duration: 0.45, ease: EASE } } };

/** A grid or list whose children (StaggerItem) arrive one after another. */
export function Stagger({ children, className, as = "div" }: { children: ReactNode; className?: string; as?: "div" | "ul" | "ol" }) {
  const C = motion[as];
  return (
    <C className={className} variants={group} initial="hidden" whileInView="show" viewport={{ once: true, margin: "0px 0px -30px 0px" }}>
      {children}
    </C>
  );
}

export function StaggerItem({ children, className, as = "div", lift = false }: { children: ReactNode; className?: string; as?: "div" | "li"; lift?: boolean }) {
  const C = motion[as];
  return (
    <C className={cn("min-w-0", className)} variants={item} whileHover={lift ? { y: -3, transition: { duration: 0.2 } } : undefined}>
      {children}
    </C>
  );
}

/** Counts a number up from zero when it first appears. */
export function CountUp({ value, decimals = 0, prefix = "", suffix = "", className }: { value: number; decimals?: number; prefix?: string; suffix?: string; className?: string }) {
  const ref = useRef<HTMLSpanElement>(null);
  const seen = useInView(ref, { once: true });
  const reduce = useReducedMotion();
  const mv = useMotionValue(reduce ? value : 0);
  const text = useTransform(mv, (v) => `${prefix}${v.toLocaleString("en-GB", { minimumFractionDigits: decimals, maximumFractionDigits: decimals })}${suffix}`);
  useEffect(() => {
    if (!seen) return;
    if (reduce) return void mv.set(value);
    const c = animate(mv, value, { duration: 1.1, ease: EASE });
    return () => c.stop();
  }, [seen, value, reduce, mv]);
  const label = `${prefix}${value.toLocaleString("en-GB", { minimumFractionDigits: decimals, maximumFractionDigits: decimals })}${suffix}`;
  return (
    <span className={cn("tabular", className)}>
      <span className="sr-only">{label}</span>
      <motion.span ref={ref} aria-hidden>{text}</motion.span>
    </span>
  );
}

/** Thin bar under the header that fills as the page scrolls. */
export { useScroll, useSpring } from "motion/react";
