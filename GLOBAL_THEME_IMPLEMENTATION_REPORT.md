# CA Bharat AI — Global Light, Dark & System Theme Implementation Report

**Status:** Implemented & Verified Locally (Uncommitted — awaiting owner approval before commit/push/deploy)  
**Scope Constraint Respected:** Visual & appearance enhancement only. Zero backend extraction algorithms, financial calculations, reconciliation rules, canonical services, ITR mappings, Excel/JSON generators, authentication logic, database schemas, or paused V2 document intelligence tasks were altered.

---

## 1. Centralized Theme Architecture

- **`ThemeProvider` & `useTheme()` (`src/context/ThemeContext.jsx`)**
  - Supports three user preferences: `'light'`, `'dark'`, and `'system'` (System Default, responsive in real time to OS `prefers-color-scheme: dark` changes via `MediaQueryList`).
  - Persists preferences in browser `localStorage` under `ca_bharat_theme_v1` without altering any database models or backend financial tables.
  - Updates `clearDemoStorage()` (`src/utils/storage.js`) so resetting demo workspace data preserves the user's selected appearance (`ca_bharat_theme_v1`) and language (`ca_bharat_language`).
  - Synchronizes `document.documentElement` classes (`light` / `dark`), `data-theme`, `data-theme-preference`, and `style.colorScheme`, plus adds `.cb-theme-ready` post-mount to ensure zero initial transition flicker and smooth `150–180ms` theme cross-fades respecting `prefers-reduced-motion`.
  - Exposes theme-aware Recharts tokens via `chartTokens` (`grid`, `axis`, `tooltipBg`, `tooltipBorder`, `tooltipText`, `legendText`, `primary`, `secondary`, `indigo`, `emerald`, `navy`, `neutralBar`, `amber`).
- **Pre-Paint Zero-FOUC Loader (`index.html`)**
  - Inline `<script>` inside `<head>` evaluates `ca_bharat_theme_v1` and OS media preference synchronously before first paint, setting `.dark`/`.light` and background color (`#09090B` vs `#F5F8FF`) prior to hydration.
- **Tailwind CSS v4 + Semantic CSS Variables (`src/index.css`)**
  - Configured Tailwind v4 custom dark variant (`@custom-variant dark (&:where(.dark, .dark *, [data-theme="dark"], [data-theme="dark"] *));`).
  - Defined semantic CSS variables for both themes:
    - **Light Mode:** Page background `#F5F8FF`, subtle `#EDF4FF`, card `#FFFFFF`, elevated `#F8FAFF`, primary text `#10243E`, secondary text `#64748B`, blue `#2563EB`, indigo `#6155F5`, emerald `#059669`, teal `#0D9488`, border `#E2E8F0`.
    - **Dark Mode (High-Contrast Obsidian & Dark Creamy Satin):** Page background `#09090B`, subtle background `#121110`, card surface `#191815` (with shiny specular top rim), elevated surface `#23211D`, sidebar `#060607`, primary text `#FFFFFF`, secondary text `#EAE6DC`, muted text `#B6B0A4`, blue `#60A5FA`, aqua mint `#5EEAD4`, emerald `#34D399`, border `#302D27` / `#47433B`.
  - Added `@layer utilities` zero-specificity `:where(html.dark)` token rules (`:not(.cb-preserve-light):not(.cb-preserve-light *):not([class*="dark:..."])`) so legacy modules, tables, inputs, `<select>` dropdowns, and semantic status tints adapt uniformly without per-file hardcoded theme branching.

---

## 2. Compact Theme Switcher Coverage (`src/components/common/ThemeSwitcher.jsx`)

Built with Lucide `Sun` (Light), `Moon` (Dark), and `Monitor` (System Default) icons in both `segmented` and `dropdown` variants with accessible `aria-label`, `aria-pressed` / `menuitemradio`, and keyboard Escape/focus handling:

| Entrypoint / Surface | Component | Placement & Behavior |
|---|---|---|
| Public Landing Page V2 (Desktop & Tablet/Mobile Header) | `src/components/workflow/WorkflowMainPage.jsx` | Navbar `landing-theme-switcher` + mobile/tablet `landing-theme-switcher-mobile` + drawer `landing-mobile-theme-switcher` |
| Landing Sign-In / Register / Portal Modal | `src/components/workflow/WorkflowMainPage.jsx` | Modal header `landing-signin-theme-switcher` |
| Backend Session / Firm Registration Modal | `src/components/common/BackendAuthModal.jsx` | Modal header `auth-modal-theme-switcher` |
| Authenticated Workspace Topbar | `src/components/layout/Topbar.jsx` | Desktop `topbar-theme-switcher` + mobile `topbar-theme-switcher-mobile` |
| Mobile Sidebar Navigation Drawer | `src/components/layout/Sidebar.jsx` | Labeled segmented switcher `mobile-sidebar-theme-switcher` |
| Client Self-Service Portal | `src/components/modules/portal/ClientPortalLayout.jsx` | Header `portal-theme-switcher` + mobile `portal-theme-switcher-mobile` |
| Client Invite Activation Page | `src/components/modules/portal/AcceptInvitePage.jsx` | Top header `invite-theme-switcher` |
| Practice Administration Settings | `src/components/modules/settings/SettingsModule.jsx` | Labeled Appearance & Display Theme card (`settings-theme-switcher`) |

Switching themes updates DOM tokens and Recharts charts immediately with zero page reload, preserving active customer context, route, and form inputs.

---

## 3. Landing Page V2, Charts & Document Viewer Isolation

- **Landing Page V2 Dual-Theme Adaptation (`src/components/workflow/WorkflowMainPage.jsx`):**
  - Preserved the 6-section layout, headlines, real synthetic case previews (`Rahul Sharma`, `ITR-1`, `AY 2026-27`), interactive customer segment cards, and footer disclosures.
  - **Light Theme Hero:** Crisp `#F5F8FF` → `#EDF4FF` → `#E6FAF5` fintech gradient canvas with frosted white floating cards (`Documents Organized`, `Financial Review Match`), alternating vibrant gradient feature blocks (`What We Do`, `Two Solutions`), Navy anchor `How It Works` strip, crisp Silver/Gold/Platinum Vision cards, energetic Final CTA, and light Footer.
  - **Dark Theme Hero & Sections:** Alternating Obsidian Black `#09090B` / `#11100E` sections, shiny dark creamy satin `#191815` floating cards & UI surfaces, high-contrast B&W (`#FFFFFF` / `#09090B`) primary accents, obsidian Gold & Silver/Platinum Vision cards, and `#060607` compact Footer.
  - Updated header responsive breakpoint (`lg:`) so tablet `768x1024` collapses cleanly into the drawer menu with zero horizontal overflow (`906px` overflow resolved → `768px`).
- **Theme-Aware Recharts (`MainDashboard.jsx`, `TaxReconciliationModule.jsx`, `InsightsDeliveryModule.jsx`):**
  - Gridlines, X/Y axis ticks, tooltips, legends, and bar/donut series adapt dynamically via `chartTokens` (including remapping `#0f2b46` Salary slices to `#60A5FA` in Dark Mode with `#F5F2EB` creamy-white axes).
- **Document Viewer & Printable Paper Isolation (`.cb-preserve-light`):**
  - `WorkbenchSourceViewer.jsx` PDF page canvas (`data-testid="pdf-document-canvas"`) verified at `rgb(255, 255, 255)` with `filter: none` in Dark Mode.
  - Document Preview modals (`DocumentIntelligenceModule.jsx`) and printable Financial Eye-Opener report previews (`InsightsDeliveryModule.jsx`) retain print-friendly white paper styling independent of UI theme.

---

## 4. Automated Test & Build Results (Post-Final Edit)

| Check | Scope | Result | Details |
|---|---|---|---|
| **Vitest Suite** (`npx vitest run --reporter=dot`) | All 14 test files (`src/context/__tests__/GlobalThemeSystem.test.jsx` + 13 existing suites) | **PASSED (`14/14` files, `46/46` tests)** | `16.02s` total; zero skipped or relaxed assertions |
| **Production Build** (`npm run build`) | Full Vite + Tailwind CSS v4 bundle | **PASSED (`605` modules in `735ms`)** | `dist/index.html` (`2.57 kB`), `dist/assets/index-DeJYBH-m.css` (`205.04 kB`), `dist/assets/index-CU37OzzY.js` (`1,534.53 kB`) |
| **Playwright Live Multi-Viewport QA** | Landing, Dashboard, ITR Studio, Financial Insights across `1920x1080`, `1440x900`, `1280x800`, `768x1024`, `390x844` in Light & Dark | **PASSED (`40/40` viewport-theme checks, `0` overflows)** | `consoleErrors: []`, `pageErrors: []`, `httpErrors: []`; reload persistence (`#09090B`) & un-inverted PDF canvas (`rgb(255, 255, 255)`) verified |

---

## 5. Side-by-Side Visual Evidence (`investor_demo_evidence/global_theme/`)

- `01_landing_hero_light.png` & `01_landing_hero_dark.png` — Landing Page V2 Hero
- `02_solutions_light.png` & `02_solutions_dark.png` — Two Powerful Solutions
- `03_vision_tiers_light.png` & `03_vision_tiers_dark.png` — Silver, Gold & Platinum Tiers
- `04_dashboard_light.png` & `04_dashboard_dark.png` — Main Practice Dashboard
- `05_customers_light.png` & `05_customers_dark.png` — Customer Management & Sandbox
- `06_doc_intelligence_light.png` & `06_doc_intelligence_dark.png` — Document Intelligence Review
- `07_reconciliation_light.png` & `07_reconciliation_dark.png` — 3-Way Cross-Reconciliation
- `08_itr_studio_light.png` & `08_itr_studio_dark.png` — ITR Preparation Studio Header & Metrics
- `08b_itr_studio_source_pdf_light.png` & `08b_itr_studio_source_pdf_dark.png` — 3-Panel Studio + Un-inverted PDF Viewer (`cb-preserve-light`)
- `09_financial_insights_light.png` & `09_financial_insights_dark.png` — Financial Intelligence Scorecard & Insights
- `09b_financial_insights_charts_light.png` & `09b_financial_insights_charts_dark.png` — Recharts Visualizations & Advisory Tiers
- `10_mobile_landing_light.png` & `10_mobile_landing_dark.png` — Mobile Landing (`390x844`)
- `11_mobile_dashboard_light.png` & `11_mobile_dashboard_dark.png` — Mobile Workspace (`390x844`)
- `12_portal_light.png` & `12_portal_dark.png` — Client Self-Service Portal

---

## 6. Known Minor Observations / Notes

- During rapid programmatic theme toggling on pages hosting Recharts SVGs, Recharts performs its standard bar/pie redraw animation (~1–1.5s), while top-level layout surfaces cross-fade cleanly in `150–180ms`.
- Local preview changes remain **uncommitted** on `main` as requested pending owner sign-off of both Light and Dark themes.
