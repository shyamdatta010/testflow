import type { ButtonHTMLAttributes, ReactNode } from "react";
import { cn } from "./cn";

export type ButtonVariant = "primary" | "secondary" | "ghost" | "danger" | "icon";
export type ButtonSize = "sm" | "md";

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
  leftIcon?: ReactNode;
  rightIcon?: ReactNode;
}

const VARIANT_CLASSES: Record<ButtonVariant, string> = {
  primary: "bg-cta-bg text-cta-fg font-semibold hover:bg-text/90 border border-transparent",
  secondary:
    "bg-bg text-text border border-border hover:bg-surface hover:border-border-strong font-medium",
  ghost:
    "bg-transparent text-text-secondary border border-transparent hover:bg-surface-active hover:text-text font-medium",
  danger: "bg-bg text-status-fail border border-status-fail/40 hover:bg-status-fail/10 font-medium",
  icon: "bg-bg text-text-secondary border border-border hover:bg-surface hover:text-text",
};

const SIZE_CLASSES: Record<ButtonSize, string> = {
  sm: "h-7 px-2.5 text-xs gap-1.5 rounded-md",
  md: "h-8 px-3 text-xs gap-1.5 rounded-md",
};

export function Button({
  variant = "secondary",
  size = "md",
  leftIcon,
  rightIcon,
  className,
  type = "button",
  children,
  ...props
}: ButtonProps) {
  const isIcon = variant === "icon";
  return (
    <button
      type={type}
      className={cn(
        "inline-flex shrink-0 items-center justify-center whitespace-nowrap transition-colors disabled:pointer-events-none disabled:opacity-55",
        isIcon ? (size === "sm" ? "h-7 w-7 rounded-md" : "h-8 w-8 rounded-md") : SIZE_CLASSES[size],
        VARIANT_CLASSES[variant],
        className,
      )}
      {...props}
    >
      {leftIcon}
      {children}
      {rightIcon}
    </button>
  );
}
