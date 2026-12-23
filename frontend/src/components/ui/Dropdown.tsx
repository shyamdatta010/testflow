import { useEffect, useRef, useState, type ReactNode } from "react";
import { cn } from "./cn";

export interface DropdownItem {
  id: string;
  label: string;
  icon?: ReactNode;
  danger?: boolean;
  disabled?: boolean;
  onSelect: () => void;
}

export interface DropdownProps {
  trigger: ReactNode;
  items: DropdownItem[];
  align?: "left" | "right";
  menuClassName?: string;
}

export function Dropdown({ trigger, items, align = "right", menuClassName }: DropdownProps) {
  const [open, setOpen] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;

    function handleClickOutside(event: MouseEvent) {
      if (containerRef.current && !containerRef.current.contains(event.target as Node)) {
        setOpen(false);
      }
    }

    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") {
        setOpen(false);
        return;
      }
      if (!["ArrowDown", "ArrowUp", "Home", "End"].includes(event.key)) return;
      const itemsEl = Array.from(
        containerRef.current?.querySelectorAll<HTMLButtonElement>(
          '[role="menuitem"]:not(:disabled)',
        ) ?? [],
      );
      if (itemsEl.length === 0) return;
      event.preventDefault();
      const idx = itemsEl.indexOf(document.activeElement as HTMLButtonElement);
      if (event.key === "Home") itemsEl[0].focus();
      else if (event.key === "End") itemsEl[itemsEl.length - 1].focus();
      else if (event.key === "ArrowDown") itemsEl[(idx + 1) % itemsEl.length].focus();
      else itemsEl[(idx - 1 + itemsEl.length) % itemsEl.length].focus();
    }

    document.addEventListener("mousedown", handleClickOutside);
    document.addEventListener("keydown", handleKeyDown);
    return () => {
      document.removeEventListener("mousedown", handleClickOutside);
      document.removeEventListener("keydown", handleKeyDown);
    };
  }, [open]);

  return (
    <div ref={containerRef} className="relative inline-flex">
      <div
        role="button"
        tabIndex={0}
        aria-haspopup="menu"
        aria-expanded={open}
        onClick={() => setOpen((prev) => !prev)}
        onKeyDown={(e) => {
          if (e.key === "Enter" || e.key === " ") {
            e.preventDefault();
            setOpen((prev) => !prev);
          }
        }}
        className="inline-flex cursor-pointer"
      >
        {trigger}
      </div>

      {open && (
        <div
          role="menu"
          className={cn(
            "tf-overlay-shadow absolute top-full z-40 mt-1.5 min-w-44 rounded-md border border-border bg-surface p-1",
            align === "right" ? "right-0" : "left-0",
            menuClassName,
          )}
        >
          {items.map((item) => (
            <button
              key={item.id}
              type="button"
              role="menuitem"
              disabled={item.disabled}
              onClick={() => {
                setOpen(false);
                item.onSelect();
              }}
              className={cn(
                "flex w-full items-center gap-2 rounded-[5px] px-2.5 py-1.5 text-left text-xs transition-colors disabled:pointer-events-none disabled:opacity-45",
                item.danger
                  ? "text-status-fail hover:bg-status-fail/10"
                  : "text-text-secondary hover:bg-surface-active hover:text-text",
              )}
            >
              {item.icon}
              <span>{item.label}</span>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
