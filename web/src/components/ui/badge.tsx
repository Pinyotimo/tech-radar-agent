import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

// shadcn/ui Badge with market-aware variants.
const badgeVariants = cva("chip transition-colors [&_svg]:size-3", {
  variants: {
    variant: { default: "", up: "up", down: "down", warn: "amber", ai: "ai", info: "blue", outline: "border border-line bg-transparent" },
  },
  defaultVariants: { variant: "default" },
});

export interface BadgeProps extends React.HTMLAttributes<HTMLSpanElement>, VariantProps<typeof badgeVariants> {}

export function Badge({ className, variant, ...props }: BadgeProps) {
  return <span className={cn(badgeVariants({ variant }), className)} {...props} />;
}

export { badgeVariants };
