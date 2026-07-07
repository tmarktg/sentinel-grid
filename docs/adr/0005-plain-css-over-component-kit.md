# ADR 0005: Plain CSS over a component kit for the dashboard

## Status
Accepted

## Context
The spec's resources list suggests "a component kit for speed" alongside React + Vite + Recharts. Sprint 3 needed a fleet grid, an alerts panel, and a chart drill-down.

## Decision
Hand-written CSS (custom properties for a light/dark palette, plain flexbox/grid layout) instead of pulling in a component library (MUI, shadcn/ui, etc.).

## Rationale
- The UI surface is small and purpose-built (status cards, a list, one chart type) -- not enough shared-component surface area for a kit to pay for its setup/theming cost within this sprint's scope.
- A component kit's default theme would need to be re-themed anyway to get the status-color semantics (good/warning/serious/critical) and light/dark support the dashboard actually needs, which is most of the work either way.
- Avoids an extra dependency surface (bundle size, version upgrades, a second design language to reconcile with Recharts' own styling) for a portfolio-scope dashboard.
- The chart and status-color work follows a validated design method (form → color → marks → interaction, six-check color validation) rather than "pick a kit and accept its defaults" -- see the CSS custom properties in `frontend/src/index.css` for the palette.

## Consequences
- Any future component reuse (a second dashboard view, a settings page) starts from these hand-written pieces rather than a kit's library -- fine at current scope, would be worth revisiting if the frontend surface grows substantially past Sprint 3's scope.
- Dark mode is `prefers-color-scheme`-driven CSS, not a kit's theme-provider toggle -- verified directly via a headless-browser screenshot with `colorScheme: "dark"` rather than assumed.
