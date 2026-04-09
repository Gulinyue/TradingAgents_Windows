# REPO-ROLE

## Fixed repository roles

### `Gulinyue/TradingAgents`

Role:

- VM runtime main repository
- online analysis, scheduling, and PostgreSQL-backed main pipeline
- stable baseline first

Baseline tag:

- `v2.1.0`

### `Gulinyue/TradingAgents_Windows`

Role:

- Windows-side full working copy
- V3/V4 development main workspace
- host-side training, inference, prediction writeback, and experimental validation

Baseline tag:

- `v3.1.0-host-alpha`

## Sync policy

Changes that should flow back into the VM main repo:

- generic query improvements
- stable ML ranking fusion
- harmless runner passthrough fields
- tests
- docs

Changes that should stay in the Windows repo:

- host-side writeback scripts
- training pipelines
- notebooks
- feature engineering
- Windows-local tools

## Explicit anti-pattern

The VM main repo must not absorb host-side experiment noise:

- notebook checkpoints
- temporary CSV files
- cached outputs
- local-only scaffolding
- unfinished experiment code
