import { Input, Select } from "../../components/ui";
import {
  defaultProfiles,
  validProfiles,
  type BrowserOption,
  type BrowserProfile,
} from "../../lib/webAutomationApi";

export function BrowserSettings({
  options,
  profiles,
  onChange,
}: {
  options: BrowserOption[];
  profiles: BrowserProfile[];
  onChange: (value: BrowserProfile[]) => void;
}) {
  function update(browser: BrowserProfile["browser"], patch: Partial<BrowserProfile>) {
    onChange(profiles.map((p) => (p.browser === browser ? { ...p, ...patch } : p)));
  }
  return (
    <fieldset className="min-w-0 space-y-2">
      <legend className="mb-2 text-xs font-medium text-text-secondary">Web browsers</legend>
      <div className="flex flex-wrap gap-4 text-xs text-text">
        {options.map((b) => {
          const selected = profiles.some((p) => p.browser === b.id);
          return (
            <label key={b.id} className="flex items-center gap-2">
              <input
                type="checkbox"
                className="accent-accent"
                checked={selected}
                disabled={!selected && !b.available}
                onChange={() =>
                  onChange(
                    selected
                      ? profiles.filter((p) => p.browser !== b.id)
                      : [...profiles, { ...defaultProfiles[0], browser: b.id }],
                  )
                }
              />
              {b.label}
              {!b.available && " (missing)"}
            </label>
          );
        })}
      </div>
      {!options.length && (
        <p className="text-xs text-text-muted">
          Browser availability unknown. The server checks installations before queueing.
        </p>
      )}
      {options
        .filter((b) => !b.available)
        .map((b) => (
          <p key={b.id} className="text-xs text-status-warn">
            {b.note}
          </p>
        ))}
      {profiles.map((p) => {
        const label = options.find((b) => b.id === p.browser)?.label ?? p.browser;
        const preset =
          p.width === 390 && p.height === 844
            ? "mobile"
            : p.width === 1280 && p.height === 720
              ? "desktop"
              : "custom";
        return (
          <div key={p.browser} className="grid grid-cols-2 items-end gap-2 md:grid-cols-4">
            <Select
              label={label + " viewport"}
              value={preset}
              options={[
                { value: "desktop", label: "Desktop" },
                { value: "mobile", label: "Mobile" },
                { value: "custom", label: "Custom", disabled: true },
              ]}
              onChange={(e) =>
                update(
                  p.browser,
                  e.target.value === "desktop"
                    ? { width: 1280, height: 720 }
                    : { width: 390, height: 844 },
                )
              }
            />
            {(["width", "height"] as const).map((k) => (
              <Input
                key={k}
                label={k === "width" ? "Width (px)" : "Height (px)"}
                aria-label={label + " " + k}
                type="number"
                min={240}
                max={2560}
                value={p[k] || ""}
                onChange={(e) => update(p.browser, { [k]: Number(e.target.value) })}
              />
            ))}
            <Select
              label={label + " mode"}
              value={p.headless ? "headless" : "headed"}
              options={[
                { value: "headless", label: "Headless" },
                { value: "headed", label: "Headed" },
              ]}
              onChange={(e) => update(p.browser, { headless: e.target.value === "headless" })}
            />
          </div>
        );
      })}
      {!validProfiles(profiles) && (
        <p role="alert" className="text-xs text-status-fail">
          Select at least one browser and enter whole dimensions from 240 to 2560 px.
        </p>
      )}
    </fieldset>
  );
}
