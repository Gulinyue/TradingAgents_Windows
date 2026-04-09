# AGENTS

## Repo identity

This repository is `Gulinyue/TradingAgents_Windows`.

Its role is fixed:

- Windows-side full working copy
- V3/V4 development main workspace
- host-side training, inference, prediction writeback, and experimental validation

It is not the VM online main repository.

The VM online main repository is `Gulinyue/TradingAgents`.

## Frozen baselines

- VM main repo baseline: `v2.1.0`
- Windows host repo baseline: `v3.1.0-host-alpha`

## Stable boundary

The stable main chain is:

`TA graph output -> runner extraction -> decision_policy -> ranking -> DB writeback`

Required boundaries:

- Do not modify `TradingAgentsGraph` for V3.1 host-side work
- `decision_policy.py` is the only action decision exit
- ML may influence ranking only
- ML must not directly change `final_action`
- When `ml_score` is missing, behavior must fall back to pure V2.1

## What may be changed here

Allowed:

- host-side writeback tools
- training and inference scripts
- generic repository read improvements
- stable ranking fusion
- harmless runner field passthrough
- validation docs and tests
- CI for regression protection

Not allowed to send back to VM main repo:

- half-finished notebooks
- temporary CSV files
- cache directories
- local experiment artifacts
- Windows-only environment noise

## Sync rule with VM main repo

Changes that should normally flow back to `Gulinyue/TradingAgents`:

- `tradingagents_runner/repositories.py` generic query improvements
- `tradingagents_runner/ranking.py` stable ML fusion
- `tradingagents_runner/runner.py` safe, non-semantic passthrough fields
- tests and documentation

Changes that should normally stay only in this repo:

- `scripts/write_model_predictions.py`
- host-side training scripts
- feature engineering code
- notebooks
- Windows-local tooling

## Validation expectation

Before considering V3.1 complete, validate:

1. host-side prediction writeback into `research.model_predictions`
2. runner-side latest prediction read with `prediction_date <= trade_date`
3. ranking fusion with:
   - ML present
   - ML absent
   - mixed batch
4. `final_action` remains unchanged

## Minimum regression checks

Run at least:

```bash
python -m pytest tests/test_v31_ranking.py
python -c "import sys; sys.path.insert(0, r'D:\TradingAgents\windows\refreshed\tradingagents_runner'); import runner"
```

If sample logs exist, also run:

```bash
python -m pytest tradingagents_runner/tests/test_runner_parse.py
```
