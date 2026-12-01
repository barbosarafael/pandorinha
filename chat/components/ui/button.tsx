import * as React from "react";
import { Slot } from "@radix-ui/react-slot";
import { cva, type VariantProps } from "class-variance-authority";
import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

const variants = cva("inline-flex items-center justify-center transition disabled:opacity-30", {
  variants: { variant: { default: "bg-indigo-500 text-white hover:bg-indigo-400" } },
  defaultVariants: { variant: "default" },
});
function cn(...inputs: ClassValue[]) { return twMerge(clsx(inputs)); }
export function Button({ className, variant, asChild = false, ...props }: React.ComponentProps<"button"> & VariantProps<typeof variants> & { asChild?: boolean }) {
  const Component = asChild ? Slot : "button";
  return <Component className={cn(variants({ variant }), className)} {...props} />;
}
