import type { ComponentProps } from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";
const buttonVariants = cva("inline-flex min-h-11 items-center justify-center rounded-lg px-4 py-2 text-sm font-semibold focus-visible:outline-2 focus-visible:outline-offset-2 disabled:opacity-50", {
  variants: { variant: { default: "bg-primary text-primary-foreground hover:brightness-95", outline: "border border-border bg-white hover:bg-muted" } },
  defaultVariants: { variant: "default" },
});
// Local native-button starter with shadcn conventions; registry install is pending.
export function Button({ className, variant, type = "button", ...props }: ComponentProps<"button"> & VariantProps<typeof buttonVariants>) {
  return <button type={type} className={cn(buttonVariants({ variant }), className)} {...props}/>;
}
