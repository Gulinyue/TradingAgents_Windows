#!/usr/bin/env python3
"""
Host-side helper for V3.1 model prediction writeback.

Supported inputs:
- CSV with headers
- JSON / JSONL list of objects

Required fields per row:
- symbol

Optional fields:
- prediction_date (defaults to --prediction-date or today)
- model_name (defaults to --model-name)
- model_version (defaults to --model-version)
- scope (`global` or `account`)
- horizon (defaults to D1)
- score
- rank_value
- label
- features_version
- account_code
- prediction_meta
"""
import argparse
import csv
import json
import sys
from datetime import date
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional


REPO_ROOT = Path(__file__).resolve().parents[1]
RUNNER_DIR = REPO_ROOT / "tradingagents_runner"
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(RUNNER_DIR))


def normalize_db_symbol(symbol: str) -> str:
    s = str(symbol).strip().upper()
    if s.endswith(".SS"):
        s = s[:-3] + ".SH"
    return s


def load_records(path: Path) -> List[Dict[str, Any]]:
    suffix = path.suffix.lower()
    if suffix == ".csv":
        with path.open("r", encoding="utf-8-sig", newline="") as fh:
            return list(csv.DictReader(fh))

    content = path.read_text(encoding="utf-8-sig").strip()
    if not content:
        return []

    if suffix == ".jsonl":
        return [json.loads(line) for line in content.splitlines() if line.strip()]

    data = json.loads(content)
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        return [data]
    raise ValueError(f"Unsupported payload in {path}")


def coerce_meta(value: Any) -> Dict[str, Any]:
    if value in (None, "", {}):
        return {}
    if isinstance(value, dict):
        return value
    if isinstance(value, str):
        return json.loads(value)
    raise ValueError(f"prediction_meta must be a dict or JSON string, got {type(value)!r}")


def resolve_account_id(account_code: Optional[str], *, strict: bool = True) -> Optional[int]:
    if not account_code:
        return None
    try:
        from repositories import AccountRepository
    except ModuleNotFoundError:
        if strict:
            raise
        return None

    repo = AccountRepository()
    account = repo.get_account_by_code(account_code)
    if not account:
        if not strict:
            return None
        raise ValueError(f"Unknown account_code: {account_code}")
    return int(account["account_id"])


def normalize_record(
    raw: Dict[str, Any],
    *,
    default_model_name: str,
    default_model_version: str,
    default_prediction_date: str,
    default_horizon: str,
    default_scope: str,
    default_account_code: Optional[str],
    resolve_accounts: bool,
) -> Dict[str, Any]:
    symbol = raw.get("symbol")
    if not symbol:
        raise ValueError("Missing required field: symbol")

    scope = str(raw.get("scope") or default_scope).strip().lower()
    if scope not in {"global", "account"}:
        raise ValueError(f"Unsupported scope: {scope}")

    account_code = raw.get("account_code") or default_account_code
    if scope == "global":
        account_code = None
    elif not account_code:
        raise ValueError("scope=account requires account_code")
    score = raw.get("score")
    rank_value = raw.get("rank_value")

    return {
        "model_name": raw.get("model_name") or default_model_name,
        "model_version": raw.get("model_version") or default_model_version,
        "prediction_date": raw.get("prediction_date") or default_prediction_date,
        "symbol": normalize_db_symbol(str(symbol)),
        "scope": scope,
        "account_code": account_code,
        "account_id": resolve_account_id(account_code, strict=resolve_accounts),
        "horizon": raw.get("horizon") or default_horizon,
        "score": None if score in (None, "") else float(score),
        "rank_value": None if rank_value in (None, "") else int(rank_value),
        "label": raw.get("label") or None,
        "features_version": raw.get("features_version") or None,
        "prediction_meta": coerce_meta(raw.get("prediction_meta")),
    }


def upsert_predictions(records: Iterable[Dict[str, Any]], *, dry_run: bool = False) -> int:
    sql = """
    INSERT INTO research.model_predictions (
        model_name,
        model_version,
        prediction_date,
        symbol,
        account_id,
        horizon,
        score,
        rank_value,
        label,
        features_version,
        prediction_meta
    )
    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    ON CONFLICT (model_name, model_version, prediction_date, symbol, horizon, account_id)
    DO UPDATE SET
        score = EXCLUDED.score,
        rank_value = EXCLUDED.rank_value,
        label = EXCLUDED.label,
        features_version = EXCLUDED.features_version,
        prediction_meta = EXCLUDED.prediction_meta,
        created_at = NOW();
    """

    rows = list(records)
    if dry_run:
        for row in rows:
            print(json.dumps(row, ensure_ascii=False))
        return len(rows)

    from psycopg2.extras import Json

    from db import get_conn

    with get_conn() as conn:
        with conn.cursor() as cur:
            for row in rows:
                cur.execute(
                    sql,
                    (
                        row["model_name"],
                        row["model_version"],
                        row["prediction_date"],
                        row["symbol"],
                        row["account_id"],
                        row["horizon"],
                        row["score"],
                        row["rank_value"],
                        row["label"],
                        row["features_version"],
                        Json(row["prediction_meta"]),
                    ),
                )
    return len(rows)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Upsert host-side model predictions into research.model_predictions")
    parser.add_argument("input_file", help="CSV / JSON / JSONL file path")
    parser.add_argument("--model-name", default="host_ml", help="Default model_name when a row omits it")
    parser.add_argument("--model-version", default="v3_1", help="Default model_version when a row omits it")
    parser.add_argument("--prediction-date", default=date.today().isoformat(), help="Default prediction_date (YYYY-MM-DD)")
    parser.add_argument("--scope", choices=["global", "account"], default="global", help="Default prediction scope")
    parser.add_argument("--account-code", help="Default account_code when --scope account or a row omits it")
    parser.add_argument("--horizon", default="D1", help="Default horizon")
    parser.add_argument("--dry-run", action="store_true", help="Print normalized rows without writing to DB")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    input_path = Path(args.input_file).resolve()
    rows = load_records(input_path)
    normalized = [
        normalize_record(
            row,
            default_model_name=args.model_name,
            default_model_version=args.model_version,
            default_prediction_date=args.prediction_date,
            default_horizon=args.horizon,
            default_scope=args.scope,
            default_account_code=args.account_code,
            resolve_accounts=not args.dry_run,
        )
        for row in rows
    ]
    count = upsert_predictions(normalized, dry_run=args.dry_run)
    mode = "dry-run" if args.dry_run else "upserted"
    print(f"{mode}: {count} rows")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
