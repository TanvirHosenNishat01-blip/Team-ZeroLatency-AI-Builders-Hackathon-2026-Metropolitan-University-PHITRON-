# Premium UI and readability pass

28 November 2026, evening Asia/Dhaka. This pass starts from the simplified interface in `c64823f`. The champion is still `xgboost_standard-v1`. No model, threshold, API, or database change.

## What still felt like a research console

Type depended on a Google font. The overview repeated investigation capacity in a second card. Drift and performance still put statistical charts in the first view. Latency opened on the full history table. There was no remembered simple versus advanced choice, and loading was a single line of text.

## What this pass changes

The app now uses a system font stack (Inter if the machine has it, otherwise the UI sans). It does not wait on a font download. Surfaces use a cool gray canvas (`#F4F7FB`), navy `#0B1F33`, and teal `#0F766E`. Cards, focus rings, and status badges stay text-labeled.

A header control switches Simple view and Advanced view and stores the choice in `sessionStorage` (`fp_view`). Simple is the default. The control does not reveal pages the role cannot open.

Simple view keeps operational status. Advanced view adds, on the pages that have them:

- Drift: PSI, KS, and the feature table.
- Model performance: ROC and the extra scores, curves, the comparison table, calibration, and the confusion matrix.
- Explanations: the training-sample contribution list.

Overview stays four KPI cards in both views, because those figures are operational. It also shows up to five latest payments from the API, and attention lines built from the live capacity and drift status. The capacity bar is no longer repeated under system health.

Latency leads with four HTTP p95 bars for batches 1, 10, 50, and 100, with a mark at 50 ms. The stored history, including p99 and the concurrent group rows, opens underneath. The 16:43 Asia/Dhaka batch-100 row is still n=200, p95 27.96 ms, inside; p99 83.79 ms.

Live updates do not insert rows while a transaction detail is open or while the feed is paused. Risk labels read Low, Moderate, High, and Critical. Recommendations read Approve, Review, and Decline, with a note that they are not payment authorizations.

Research opens with four short innovation cards and a four-step flow, then the measured benchmark. Simulation scenarios are selectable cards. Investigations show how many listed cases are still open and how many are high or critical.

Loading states keep a skeleton row in the page instead of a blank line. Errors can be retried from the overview.

## Measured checks

- Vitest: 6 passed. The overview test also switches to Advanced view and checks that the preference is stored.
- `tsc` and `npm run build` succeeded. The first script is 277 kB (89 kB gzip). Chart code stays in a separate 396 kB chunk. The HTML file no longer requests Google fonts (0.63 kB).
- Backend pytest: 17 passed.
- Browser at 1280 px: Overview heading and four KPIs, five latest payments, Advanced view stayed pressed across Drift and Latency. Drift still says "No confirmed change in fraud behavior yet." Latency bars read 7.18, 9.43, 17.52, and 27.96 ms for batches 1, 10, 50, and 100, each with n=200. The history table still has the inside and outside rows.
- Browser at 390 px: menu Close control, overview does not scroll sideways.
- Headless overflow: all ten pages at 320, 375, 390, 480, 768, 1024, 1280, 1366, 1440, and 1920 px. 100 views, no document-level horizontal overflow.

Screenshots: `/opt/cursor/artifacts/shots8/`. Video: `/opt/cursor/artifacts/fraudpulse-view-toggle-check.webm`. The earlier shots in `shots6` and `shots7` are the interface this pass started from.

## Still limited

Overview looks the same in both views on purpose. The difference shows on drift, performance, and explanations. This was not a screen-reader certification. Wide history tables still scroll inside their panels. The chart chunk is unchanged in size. Demo passwords are unchanged. The investigation queue in the running demo is still 17 of 100, including the earlier explanation check.
