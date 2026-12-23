# GUI Guidelines & Design System — TestFlow

**Status:** **APPROVED & LOCKED — Primary Visual Source of Truth**  
**Last Updated:** 2026-12-22  
**Visual Reference:** [design/reference-gui.jpg](../design/reference-gui.jpg) (archived copy also at [assets/reference-gui.jpg](assets/reference-gui.jpg), `1446×872`).

> [!IMPORTANT]
> **Theme Preservation Rule:** All TestFlow pages must preserve the exact dark monochrome developer-tool identity, surface hierarchy, hairline borders, semantic left-accent KPI cards, rounded-top blue bar chart, and compact sidebar/topbar proportions of the approved reference image. **Do not** replace this with a generic admin template or redesign it without explicit user approval.
> **Zero Hardcoded Data Rule:** Reference brand names ("Posium") and sample records ("Gmail Web App", "iOS", "Android", "Wyes Myers / Acme", sample counts) are **never** hardcoded into production screens.

---

## 1. Colour Palette (Pixel-Sampled From Reference)

### 1.1 Background & Surface Hierarchy
| Role | CSS Variable | Hex | Tailwind Token | Usage |
| :--- | :--- | :--- | :--- | :--- |
| Main Canvas | `--color-bg` | `#09090B` | `bg-bg` | Workspace background, topbar, KPI cards, chart card, table rows, outlined dark buttons |
| Elevated Chrome / Sidebar | `--color-surface` | `#18181A` | `bg-surface` | Left sidebar, table header row, modal header/footer chrome, toast surface |
| Active / Hover Surface | `--color-surface-active` | `#28282A` | `bg-surface-active` | Active sidebar item, active topbar tab pill, dropdown hover item |
| Subtle Hover Row | `--color-surface-hover` | `#131316` | `bg-surface-hover` | Table body row hover tint |
| Hairline Border | `--color-border` | `#27272A` | `border-border` | 1 px panel outlines, inputs, buttons, table dividers, sidebar edge |
| Subtle Gridline | `--color-border-subtle` | `#1F1F22` | `border-border-subtle` | Faint horizontal chart gridlines |
| Modal Backdrop | `--color-backdrop` | `rgba(9, 9, 11, 0.72)` | — | Dimmed backdrop behind modals/drawers |

### 1.2 Text & Monochrome CTA Colours
| Role | CSS Variable | Hex | Tailwind Token | Usage |
| :--- | :--- | :--- | :--- | :--- |
| Primary Text | `--color-text` | `#FAFAFA` | `text-text` | Headings, KPI numerals (`#FFFFFF`), table titles, active labels |
| Secondary Text | `--color-text-secondary` | `#A1A1AA` | `text-text-secondary` | Inactive nav links, dates, durations, subtitles, descriptions |
| Muted Text | `--color-text-muted` | `#71717A` | `text-text-muted` | Section captions (`Recent Projects`), axis labels, placeholders |
| Primary CTA Fill | `--color-cta-bg` | `#FFFFFF` | `bg-cta-bg` | Primary button (`+ New Run`) |
| Primary CTA Text | `--color-cta-fg` | `#09090B` | `text-cta-fg` | Label and icon inside primary white button |

### 1.3 Accent & Semantic Status Colours
| Role | CSS Variable | Hex | Tailwind Token | Usage |
| :--- | :--- | :--- | :--- | :--- |
| Passed / Healthy | `--color-status-pass` | `#22A04F` | `text-status-pass` / `bg-status-pass` | KPI left accent bar, `CheckCircle2` outline icon, passed badge |
| Flaky / Warning / Unset | `--color-status-warn` | `#E9A119` | `text-status-warn` / `bg-status-warn` | KPI left accent bar, `AlertTriangle` outline icon, brand flask accent |
| Failed / Error / Critical | `--color-status-fail` | `#D02C2B` | `text-status-fail` / `bg-status-fail` | KPI left accent bar, `XCircle` outline icon, destructive action |
| Chart Bar Primary | `--color-chart-primary` | `#2063EF` | `bg-chart-primary` | Rounded-top vertical bar chart (`Runs per day`) |
| Chart Bar Hover | `--color-chart-hover` | `#3B82F6` | `bg-chart-hover` | Active bar hover state |

---

## 2. Typography, Sizes & Weights

| Element | Font Stack | Size | Weight | Tracking / Numerals |
| :--- | :--- | :---: | :---: | :--- |
| UI Sans | `Inter`, system-ui, `-apple-system`, `Segoe UI`, sans-serif | `14px` base | `400` / `500` / `600` | Default crisp legibility |
| Brand Wordmark | Sans | `15px` | `600` (Semibold) | `-0.015em` |
| Topbar Breadcrumb / Tabs | Sans | `12px–13px` | `500` (Medium) | Single line, `whitespace-nowrap` |
| Sidebar Group Label | Sans | `11px–12px` | `500` (Medium) | Muted `#71717A` |
| Sidebar Nav Link | Sans | `13px` | `400` (`500` active) | Compact row height `32px` |
| KPI Numeral | Sans | `26px` | `600` (Semibold) | `tabular-nums`, line-height `1.1` |
| KPI Label | Sans | `12px` | `400` | Secondary `#A1A1AA` |
| Chart Caption | Sans | `12px` | `500` | Centered beneath X-axis |
| Table Header | Sans | `12px` | `500` | `#A1A1AA`, dual-chevron sort icons |
| Table Primary Title | Sans | `13px` | `500` | `#FAFAFA` |
| Table Subtitle | Sans | `11.5px` | `400` | `#A1A1AA` |
| Monospace (IDs, Logs, JSON, Dates) | `JetBrains Mono`, `ui-monospace`, monospace | `12px` | `400` | `tabular-nums` |

---

## 3. Dimensions, Layout & Spacing System

- **Spacing Scale:** `4px` base grid (`4 / 8 / 12 / 16 / 20 / 24 px`).
- **Sidebar Dimensions:**
  - Width: **`240px`** (`w-60`) expanded, collapsible via topbar `PanelLeft` toggle.
  - Background `#18181A`, right border `1px solid #27272A`.
  - Top padding `14px`, horizontal item padding `12px`, nav row height `32px`.
  - Structure (top → bottom): Brand logo (`TestFlow`) → Full-width dark outlined button (`New AI Session`) → Primary Nav (`Search`, `Home`, `Projects`, `Dashboards`, `Settings`) → `Recent Projects` + `View All >` → `Recent AI Chats` + `View All >` → Footer User Switcher.
- **Header (Topbar) Layout:**
  - Height: **`48px`** (`h-12`), sticky top, `#09090B` background, bottom border `1px solid #27272A`.
  - Left zone: Sidebar toggle icon + breadcrumb (`Projects / <Active>`) + optional favorite star.
  - Center zone: Segmented view tabs (`Overview`, `Tests`, `Runs`, `Defects`); active tab uses `#28282A` pill.
  - Right zone: Inverted white primary CTA **`+ New Run`** + `...` overflow dropdown menu.
- **Main Content Area:**
  - Padding: `16px–20px` (`p-4` / `p-5`), vertical section gap **`14px–16px`** (`space-y-4`).
  - Standard Dashboard 4-Row Composition:
    1. **KPI Strip:** 3 equal-width flat dark cards (`grid-cols-1 md:grid-cols-3 gap-3`).
    2. **Activity Chart Panel:** Full-width flat dark card (`~200px` chart height).
    3. **Table Toolbar:** Search input (flex-1) + live row count (`X of Y row(s) filtered`) + filter icon button + view selector dropdown (`Case View v`).
    4. **Data Table:** Full-width bordered table with `#18181A` header bar, hairline rows, leading status icon + 2-line Name cell, sortable `Date` & `Duration` columns, trailing `...` action dropdown.

---

## 4. Border Radius, Shadows & Gradients

- **Shadows:** **None on static surfaces.** Strictly flat, crisp border-driven layering. Minimal subtle shadow (`0 12px 32px rgba(0, 0, 0, 0.55)`) permitted **only** on floating overlays (Dropdowns, Tooltips, Modals, Notifications) for clear Z-separation.
- **Gradients:** **None.** Solid flat dark surfaces and crisp solid accents only.
- **Border Radius:**
  - Outer cards, chart panel, table wrapper, modals: `8px` (`--radius-lg` / `rounded-lg`).
  - Buttons, inputs, active sidebar pill, topbar tabs, dropdown menus, toasts: `6px` (`--radius-md` / `rounded-md`).
  - Status badges: `5px` (`rounded-md`).
  - Chart bar tops: `[4, 4, 0, 0]` (`4px` rounded top corners, flat bottom baseline).
  - KPI vertical accent bar: `3px` width, `2px` right radius.

---

## 5. Reusable Component Specifications (`frontend/src/components/ui/`)

| Component | Styling & Behavior Contract |
| :--- | :--- |
| **`Button`** | Variants: `primary` (`#FFFFFF` bg / `#09090B` text), `secondary` (`#09090B` bg / `1px #27272A` border / `#FAFAFA`), `ghost` (transparent / hover `#28282A`), `danger` (`#D02C2B` accent), `icon` (square compact control). Sizes: `sm`, `md`. |
| **`Input`** | `#09090B` fill, `1px solid #27272A`, `rounded-md`, optional leading icon slot (`Search`), focus border `#52525B`, error border `#D02C2B` + caption. |
| **`Card` / `KpiCard`** | `#09090B` fill, `1px solid #27272A`, `rounded-lg`. `KpiCard` includes signature `3px` left accent bar (`pass`/`warn`/`fail`), bold `tabular-nums` value, Lucide outline icon, muted label, optional right-side filter icon button. |
| **`DataTable`** | Outer `1px solid #27272A rounded-lg overflow-hidden`, header `#18181A`, sortable headers with dual chevron (`ChevronsUpDown`), body `#09090B` with `1px #27272A` row dividers and subtle `#131316` hover. Supports empty & loading skeleton states. |
| **`Modal`** | Dimmed backdrop (`rgba(9,9,11,0.72)`), `Escape` & backdrop dismiss, `#18181A` header border, `#09090B` body, `#27272A` border. |
| **`Dropdown`** | Trigger slot + floating `#18181A` menu with `1px solid #27272A` border, subtle overlay shadow, click-outside & `Escape` dismiss, `#28282A` item hover. |
| **`Badge`** | Flat bordered pill pairing optional outline icon + concise label (`neutral`, `pass`, `warn`, `fail`, `info`). Never relies on color alone. |
| **`RunsBarChart`** | Recharts `<BarChart>` with `#2063EF` bars (`radius={[4,4,0,0]}`), faint `#1F1F22` horizontal gridlines, vertical gridlines disabled, `#71717A` ticks, custom dark `#18181A` tooltip, centered X caption, honest empty-state overlay when zero bars exist. |
| **`Tooltip`** | Dark `#18181A` pill, `1px solid #27272A`, `11px` `#FAFAFA` text shown on hover/focus. |
| **`Notification` (Toast)** | Top-right/bottom-right stack of bordered `#18181A` toasts with semantic outline icon, title, optional detail, dismiss button, auto-timeout. |

---

## 6. Iconography & Visual Hierarchy
- **Icon library:** `lucide-react` (MIT open source, consistent `1.75px` stroke outline style matching reference screenshot).
- **Key icons:** `FlaskConical` (brand), `Sparkles` (AI Session), `Search`, `Home`, `Clock` / `FolderKanban` (Projects), `BookOpen` (Dashboards), `Settings`, `PanelLeft`, `Plus`, `CheckCircle2`, `AlertTriangle`, `XCircle`, `SlidersHorizontal`, `ChevronsUpDown`, `MoreHorizontal`, `ChevronDown`, `ChevronRight`, `User`, `Star`.
- **Visual Hierarchy:** Eye moves top-left → **3 semantic KPI cards** (immediate pass/warn/fail pulse) → **blue execution trend chart** (momentum) → **search/filter toolbar** → **scannable status-icon test table**.

---

## 7. Design System Implementation Files
- CSS variables & Tailwind v4 `@theme` tokens: [`frontend/src/index.css`](../frontend/src/index.css)
- Shared UI primitives barrel: [`frontend/src/components/ui/index.ts`](../frontend/src/components/ui/index.ts)
- Shared layout shell: [`frontend/src/components/layout/AppShell.tsx`](../frontend/src/components/layout/AppShell.tsx)
- Dashboard layout: [`frontend/src/features/dashboard/DashboardPage.tsx`](../frontend/src/features/dashboard/DashboardPage.tsx)

---

## 8. Cycle 2 Visual, Accessibility & Blob-Cleanup Hardening (2026-12-23)

All refinements strictly preserve the locked dark monochrome palette (`#09090B`, `#18181A`, `#28282A`, `#27272A`, `#FAFAFA`, `#A1A1AA`, `#71717A`, `#22A04F`, `#E9A119`, `#D02C2B`, `#2063EF`), sidebar identity, typography, and flat border-driven layout philosophy.

### 8.1 Reusable Primitive & Usability Improvements
- **Blob URL Cleanup (`useObjectUrlPreview.ts`):** Centralizes object-URL lifecycle management for image/artifact previews, guaranteeing `URL.revokeObjectURL()` on preview replacement, modal close, and component unmount. Wired into `BugTrackerPage.tsx`, `TestExecutionPage.tsx`, and `WebAutomationPage.tsx` (eliminating leak paths when replacing open previews or unmounting pages). Download helpers (`analyticsApi.ts`, `requirementsApi.ts`, `TestCaseExchangeModal.tsx`, `TestCasesPage.tsx`, `TestSuitesPage.tsx`) already revoke immediately after click.
- **Screenshot Preview Interactions (`ScreenshotPreviewModal.tsx`):** Reusable zoomable lightbox supporting Fit / `100%–250%` zoom controls, keyboard shortcuts (`+`, `-`, `0`, `Escape`), scroll-contained inspection, and one-click download across failure screenshots, manual evidence, defect attachments, and web automation step captures.
- **Modal Accessibility (`Modal.tsx`):** Replaced hardcoded `tf-modal-title` with unique `useId()` IDs (`aria-labelledby`, `aria-describedby`), added focus restoration to the triggering control on close, constrained outer height (`max-h-[calc(100vh-2rem)]`) with a scrollable inner body and sticky header/footer, and enabled safe header title truncation + wrapped descriptions (`tf-wrap`).
- **Notifications (`Notification.tsx`):** Tracked auto-dismiss timers in a `Map` cleared on manual dismiss and provider unmount; mapped `fail` toasts to `role="alert"` / `aria-live="assertive"` (with subtle `border-status-fail/45`) and non-error toasts to `role="status"` / `aria-live="polite"`; improved dismiss button contrast (`text-text-secondary`) and long-text wrapping (`tf-wrap`).
- **Data Tables (`DataTable.tsx`):** Added dynamic `aria-sort` (`ascending`, `descending`, `none`) on sortable column headers and staggered skeleton row widths (`w-3/4`, `w-1/2`, `w-2/3`, `w-4/5`).
- **Dropdowns (`Dropdown.tsx`):** Added `ArrowDown`, `ArrowUp`, `Home`, and `End` roving keyboard focus across enabled `[role="menuitem"]` entries while keeping `Escape` dismiss.
- **Copy, Wrapping & Anchor Clearance (`RunsBarChart.tsx`, `States.tsx`, `index.css`):** Removed stale `"PostgreSQL"` / `"Phase 3+"` placeholder strings from empty/preview states, added `scroll-padding-top: var(--topbar-height)` for sticky-header keyboard focus clearance, and added `.tf-wrap` (`overflow-wrap: anywhere; word-break: break-word`) for long URLs, IDs, and error strings.

### 8.2 Verification Summary
- **Unit & A11y Regression Tests:** `frontend/src/__tests__/UiPrimitivesA11y.test.tsx` (5 tests covering blob URL revocation on replace/close/unmount, unique nested Modal ARIA IDs + `aria-describedby`, `DataTable` `aria-sort`, assertive vs. polite toasts, and `ScreenshotPreviewModal` zoom). Full suite: **11/11 test files, 33/33 Vitest tests passed**; Prettier, ESLint, `tsc -b --noEmit`, and `vite build` (`5.35s`) all green.
- **Responsive Browser Audit (`after` build):** Zero page errors (`PAGE_ERRORS: []`) and zero horizontal overflows (`OVERFLOWS: []`) at Desktop (`1440×900`), Laptop (`1280×720`), Tablet (`768×1024`), and Mobile (`390×844`).

### 8.3 Before & After Screenshots
| View / Viewport | Before | After |
| :--- | :---: | :---: |
| Dashboard — Desktop (`1440×900`) | [before/dashboard_desktop.png](assets/ux/before/dashboard_desktop.png) | [after/dashboard_desktop.png](assets/ux/after/dashboard_desktop.png) |
| Dashboard — Laptop (`1280×720`) | [before/dashboard_laptop.png](assets/ux/before/dashboard_laptop.png) | [after/dashboard_laptop.png](assets/ux/after/dashboard_laptop.png) |
| Dashboard — Tablet (`768×1024`) | [before/dashboard_tablet.png](assets/ux/before/dashboard_tablet.png) | [after/dashboard_tablet.png](assets/ux/after/dashboard_tablet.png) |
| Dashboard — Mobile (`390×844`) | [before/dashboard_mobile.png](assets/ux/before/dashboard_mobile.png) | [after/dashboard_mobile.png](assets/ux/after/dashboard_mobile.png) |
| Test Execution (`1440×900`) | [before/test_execution_desktop.png](assets/ux/before/test_execution_desktop.png) | [after/test_execution_desktop.png](assets/ux/after/test_execution_desktop.png) |
| Scheduled Tests (`1440×900`) | [before/schedules_desktop.png](assets/ux/before/schedules_desktop.png) | [after/schedules_desktop.png](assets/ux/after/schedules_desktop.png) |
| AI Test Generator (`1440×900`) | [before/ai_generator_desktop.png](assets/ux/before/ai_generator_desktop.png) | [after/ai_generator_desktop.png](assets/ux/after/ai_generator_desktop.png) |
| Bug Tracker (`1440×900`) | [before/bug_tracker_desktop.png](assets/ux/before/bug_tracker_desktop.png) | [after/bug_tracker_desktop.png](assets/ux/after/bug_tracker_desktop.png) |
