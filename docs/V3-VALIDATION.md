# TradingAgents V3.1 Validation

## Scope

V3.1 only adds host-side model prediction writeback and VM-side ranking fusion.

Boundary kept unchanged:

- `TradingAgentsGraph` unchanged
- `decision_policy.py` action semantics unchanged
- ML does not modify `final_action`
- when `ml_score` is missing, ranking falls back to pure V2

## Validation Matrix

### 1. With ML score

Input:

- `decision_rank_score = 0.80`
- `ml_score = 0.60`

Expected:

- `normalized_ml_score = 0.60`
- `final_rank_score = 0.8 * 0.80 + 0.2 * 0.60 = 0.76`
- `final_action` unchanged

Covered by:

- `tests/test_v31_ranking.py::test_v31_ranking_with_ml_score`

### 2. Without ML score

Input:

- `decision_rank_score = 0.80`
- `ml_score = null`

Expected:

- `normalized_ml_score = null`
- `final_rank_score = 0.80`
- `ranking_blend_applied = false`
- behavior matches V2

Covered by:

- `tests/test_v31_ranking.py::test_v31_ranking_without_ml_score_falls_back_to_v2`

### 3. Mixed batch

Input:

- one symbol without ML
- two symbols with ML

Expected:

- ranking sorts by `final_rank_score`
- symbols without ML still participate using `decision_rank_score`
- `candidate_bucket` and `final_action` remain unchanged

Covered by:

- `tests/test_v31_ranking.py::test_v31_ranking_mixed_batch_orders_by_final_rank_score`

## Host Writeback Validation

Script:

- `scripts/write_model_predictions.py`

Dry-run:

```bash
python scripts/write_model_predictions.py sample_predictions.csv --dry-run
```

Write:

```bash
python scripts/write_model_predictions.py sample_predictions.csv --model-name host_ml --model-version v3_1
```

Expected:

- rows are normalized to `.SH/.SZ`
- `account_code` resolves to `account_id`
- inserts are idempotent via `ON CONFLICT`
- rerun updates `score/rank_value/label/features_version/prediction_meta`

## Runtime Verification

Recommended VM-side spot checks after writeback:

1. Query `research.model_predictions` and confirm latest row exists for the symbol and analysis date.
2. Run `analyze()` for the same symbol/account.
3. Confirm returned payload contains:
   - `ml_score`
   - `normalized_ml_score`
   - `final_rank_score`
   - unchanged `decision`
4. Run `rank_results()` on a mixed batch and confirm order changes only through `final_rank_score`.

## Real Integration Finding

First real DB integration exposed a prediction-scope contract issue.

Problem:

- global predictions could not be consumed by account-context reads

Root cause:

- the original account-context read path only effectively consumed `account_id = current_account`

Fix:

- prediction lookup now follows `account-level first, global fallback`
- account-level means `account_id IS NOT NULL`
- global-level means `account_id IS NULL`

Conclusion:

- `research.model_predictions` now supports two scopes:
  - account-scoped prediction
  - global prediction
- read contract is now fixed as:
  - prefer account-scoped prediction
  - fallback to global prediction when account-scoped prediction is missing

Regression coverage:

- `tests/test_prediction_scope.py::test_account_prediction_is_preferred_over_global_prediction`
- `tests/test_prediction_scope.py::test_global_prediction_is_used_as_fallback_when_account_prediction_missing`

## Rollback

Rollback is file-local and low-risk:

- revert `tradingagents_runner/ranking.py`
- revert `tradingagents_runner/repositories.py`
- revert `tradingagents_runner/portfolio_snapshot.py`
- revert `tradingagents_runner/runner.py`
- stop using `scripts/write_model_predictions.py`

No schema rollback is required because V3.1 reuses existing `research.model_predictions`.
