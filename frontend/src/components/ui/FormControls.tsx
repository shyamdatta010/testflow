import type { InputHTMLAttributes, SelectHTMLAttributes, TextareaHTMLAttributes } from "react";
import {
  useId,
  type InputHTMLAttributes,
  type SelectHTMLAttributes,
  type TextareaHTMLAttributes,
} from "react";
import { ChevronDown } from "lucide-react";
import { cn } from "./cn";

export interface SelectOption {
  value: string;
  label: string;
  disabled?: boolean;
}

export interface SelectProps extends SelectHTMLAttributes<HTMLSelectElement> {
  label?: string;
  error?: string;
  options: SelectOption[];
  containerClassName?: string;
}

export function Select({
  label,
  error,
  options,
  className,
  containerClassName,
  id,
  ...props
}: SelectProps) {
  const generatedId = useId();
  const controlId = id ?? generatedId;
  return (
    <div className={cn("flex flex-col gap-1", containerClassName)}>
      {label && (
        <label htmlFor={id} className="text-xs font-medium text-text-secondary">
        <label htmlFor={controlId} className="text-xs font-medium text-text-secondary">
          {label}
        </label>
      )}
      <div className="relative">
        <select
          id={id}
          id={controlId}
          className={cn(
            "h-8 w-full appearance-none rounded-md border bg-bg pr-8 pl-2.5 text-xs text-text transition-colors focus:border-border-strong focus:outline-none",
            error ? "border-status-fail" : "border-border",
            className,
          )}
          {...props}
        >
          {options.map((opt) => (
            <option
              key={opt.value}
              value={opt.value}
              disabled={opt.disabled}
              className="bg-surface text-text disabled:text-text-muted"
            >
              {opt.label}
            </option>
          ))}
        </select>
        <ChevronDown
          className="pointer-events-none absolute top-1/2 right-2 h-3.5 w-3.5 -translate-y-1/2 text-text-muted"
          aria-hidden="true"
        />
      </div>
      {error && <span className="text-[11px] text-status-fail">{error}</span>}
    </div>
  );
}

export interface TextareaProps extends TextareaHTMLAttributes<HTMLTextAreaElement> {
  label?: string;
  error?: string;
  containerClassName?: string;
}

export function Textarea({
  label,
  error,
  className,
  containerClassName,
  id,
  ...props
}: TextareaProps) {
  const generatedId = useId();
  const controlId = id ?? generatedId;
  return (
    <div className={cn("flex flex-col gap-1", containerClassName)}>
      {label && (
        <label htmlFor={id} className="text-xs font-medium text-text-secondary">
        <label htmlFor={controlId} className="text-xs font-medium text-text-secondary">
          {label}
        </label>
      )}
      <textarea
        id={id}
        id={controlId}
        className={cn(
          "w-full rounded-md border bg-bg px-3 py-2 text-xs text-text placeholder:text-text-muted transition-colors focus:border-border-strong focus:outline-none",
          error ? "border-status-fail" : "border-border",
          className,
        )}
        {...props}
      />
      {error && <span className="text-[11px] text-status-fail">{error}</span>}
    </div>
  );
}

export interface FormFieldHintProps extends InputHTMLAttributes<HTMLSpanElement> {
  text: string;
}
