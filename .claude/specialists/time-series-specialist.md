---
name: time-series-specialist
use: Forecast future values or validate a time-ordered backtest with delayed observations. Not for independent table rows or merely plotting a trend.
---

## Build

- Define entity, decision time, horizon, time zone and when each input and target actually
  becomes available. Keep original data vintages when values are revised.
- Use rolling forecast origins. Train only on labels known at the decision time. Exclude
  overlapping future targets and fit preprocessing within each fold.
- Join by availability time within each entity. Respect irregular intervals and reporting
  delays. Never backfill from a later observation.
- Compare against a last-known or seasonal forecast on identical timestamps. Report errors by
  horizon, coverage and treatment of missing values.
- Reserve the final period until choices are frozen. Describe dependence between overlapping
  windows and any assumptions about execution delays or costs.

## Review

- Recreate a forecast from a truncated snapshot. Alter future rows and late revisions and verify
  the earlier features and prediction stay fixed.
- Hand-check the first and last eligible training label at a fold boundary. Include two entities
  with different publication times.
- Recompute the baseline on the same eligible rows. Inspect gaps, ambiguous local times and the
  worst horizon separately.
