# UI and UX refinement

28 November 2026, afternoon Asia/Dhaka. The champion is still `xgboost_standard-v1`. Scoring, thresholds, the database, and the stored latency rows were not changed. This pass only changes the interface.

## What was wrong

The overview showed eight metric cards plus three more panels, including model, drift, and analyst-time figures, for every role. Drift led with PSI, KS, and the words "concept drift confirmed." Explanations led with reconstruction error. The latency table had no way to tell two runs apart until the previous pass, and on a narrow screen the last header had been clipped. Investigations hid the status column once the table was wider than a phone. Navigation was one flat list. The production bundle was a single 707 kB script.

## What changed

The overview now has four primary figures: transactions processed, payments flagged for investigation, today's investigation capacity, and scoring latency. A source bar uses the real source counts. System health, the next step for the signed-in role, and an optional "More operating figures" panel sit below. Estimated loss and analyst hours are in that panel, not in the first row.

Navigation is grouped into Workspace, Intelligence, and System. The desktop sidebar can collapse. A phone gets a menu with a Close control. Payment operations does not see explanations, drift, performance, or governance. A fraud analyst does not see drift, performance, governance, or the simulation lab. Those limits match the existing route list. The server still enforces them.

Drift, explanations, performance, simulation, and research lead with a short statement. PSI, KS, signed SHAP values, extra test metrics, calibration, and simulation seed or prevalence sit in disclosure panels. The drift page says "No confirmed change in fraud behavior yet" when that flag is false. Simulation results are labeled as a different cohort from the chronological test PR-AUC.

Promote and rollback ask for confirmation before the request is sent. The decision-threshold field displays four decimal places. It is not written back unless someone edits it and saves.

On a phone, investigations are a stacked list so the status stays on screen. The wide measurement table on Latency & health still scrolls inside its card.

Chart pages load in separate scripts. The main bundle is 271 kB (87 kB gzip). The chart code is a 396 kB chunk loaded with model performance and explanations. The earlier single bundle was 707 kB.

## Design tokens

`frontend/tailwind.config.js` and `frontend/src/index.css` now share one palette: canvas `#F8FAFC`, ink `#0F172A`, border `#E2E8F0`, accent `#0F766E`. Focus rings stay teal. `prefers-reduced-motion` shortens transitions. KPI and latency figures use tabular numerals. Risk still uses a text label inside the badge, not color alone.

## Checks that were run

- `tsc --noEmit` and `npm run build` succeeded.
- Vitest: 6 passed. New cases cover the four overview cards, the closed operating-figures panel, pausing live updates, and the analyst navigation.
- Backend pytest: 17 passed. No backend file was edited.
- Browser, ML engineer, about 1280 px: all ten pages loaded, no console errors, no document-level horizontal scroll. Drift showed "No confirmed change in fraud behavior yet." Latency still showed the 16:43 Asia/Dhaka `full_http` batch 100 row, n=200, p95 27.96, inside.
- Browser roles: operations saw Overview, Live transactions, Investigations, Latency & health, Simulation lab, Research. The analyst saw Overview, Live transactions, Investigations, Explanations, Latency & health, Research.
- Browser at 390 px, after the follow-up fix: Menu and Sign out stay on one line, the drawer has Close, and investigation status is visible without a page-level scrollbar.
- A headless pass then opened all ten pages at 320, 375, 390, 480, 768, 1024, 1280, 1366, 1440, and 1920 px (100 views). Document `scrollWidth` never exceeded `clientWidth`. Inner tables may still scroll inside their cards. That pass was not a visual read of every width.

Screenshots and video from the visual pass:

- `/opt/cursor/artifacts/fraudpulse-roles-and-mobile-check.webm`
- `/opt/cursor/artifacts/fraudpulse-mobile-fixes-check.webm`
- `/opt/cursor/artifacts/shots6/` and `/opt/cursor/artifacts/shots7/`

## How to demonstrate

Sign in as the ML engineer (`ml@fraudpulse.local` / `demo-ml-pass`).

1. Overview: four figures and the active model.
2. Live transactions: pause the feed, open Details. The recommendation is not a proof of fraud.
3. Investigations: capacity is 17 of 100 in the current demo database, including one explanation check from the earlier audit. Open a case. The status is an analyst decision, not a chargeback.
4. Explanations: read the plain-language contributors, then open the signed values.
5. Drift monitor: pattern shift can be significant while fraud behavior is not confirmed, and automatic replacement is off.
6. Model performance: chronological test figures. Do not quote a simulation PR-AUC as this result.
7. Latency & health: the n=200 HTTP rows. p95 can be inside 50 ms while p99 is not. That is the measurement.
8. Governance: promotion and rollback ask before they run. Cancel the dialog.
9. Sign out and sign in as operations or the analyst to show the shorter navigation.

Do not delete investigation history to reset the demo. A new simulation is labeled as a simulation and can be stopped. The existing cases stay.

## Remaining limits

This was not a certified WCAG audit and not a screen-reader pass. Focus rings, names, and dialog escape were checked in code and in the browser flows above. The latency table is still wide on purpose. The chart chunk is still large; it is no longer on the first load. Demo passwords and the per-process rate limit are unchanged. The stored threshold is still the validation value; the field only looks like 0.1000 until someone saves an edit.
