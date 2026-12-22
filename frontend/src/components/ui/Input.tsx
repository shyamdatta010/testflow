import { useId, type InputHTMLAttributes, type ReactNode } from "react";
import { cn } from "./cn";

export interface InputProps extends InputHTMLAttributes<HTMLInputElement> {
  label?: string;
  error?: string;
  leadingIcon?: ReactNode;
  containerClassName?: string;
}

export function Input({
  label,
  error,
  leadingIcon,
  className,
  containerClassName,
  id,
  ...props
}: InputProps) {
  const autoId = useId();
  const inputId = id ?? autoId;
  return (
    <div className={cn("flex flex-col gap-1", containerClassName)}>
      {label && (
        <label htmlFor={inputId} className="text-xs font-medium text-text-secondary">
          {label}
        </label>
      )}
      <div className="relative flex items-center">
        {leadingIcon && (
          <span
            className="pointer-events-none absolute left-2.5 flex items-center text-text-muted"
            aria-hidden="true"
          >
            {leadingIcon}
          </span>
        )}
        <input
          id={inputId}
          className={cn(
            "h-8 w-full rounded-md border bg-bg text-xs text-text placeholder:text-text-muted transition-colors focus:border-border-strong focus:outline-none",
            leadingIcon ? "pl-8 pr-3" : "px-3",
            error ? "border-status-fail" : "border-border",
            className,
          )}
          {...props}
        />
      </div>
      {error && <span className="text-[11px] text-status-fail">{error}</span>}
    </div>
  );
}
