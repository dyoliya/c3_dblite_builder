import csv
from datetime import datetime
from pathlib import Path
from typing import Iterable

from c3_config import LOCAL_TZ
from c3_paths import get_app_base_dir


AUDIT_COLUMNS = [
    "run_timestamp",
    "category",
    "source_sheet_url",
    "sheet_row_number",
    "reason",
    "c3_id",
    "date_uploaded",
    "unique_db_id",
    "deal_id",
    "opt_out_medium",
    "opt_out_contact",
]


def get_audit_log_path() -> Path:
    logs_dir = get_app_base_dir() / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(LOCAL_TZ).strftime("%Y%m%d_%H%M%S")
    return logs_dir / f"c3_import_audit_{timestamp}.csv"


def normalize_audit_row(row: dict, run_timestamp: str) -> dict:
    return {
        "run_timestamp": run_timestamp,
        "category": row.get("category"),
        "source_sheet_url": row.get("source_sheet_url"),
        "sheet_row_number": row.get("sheet_row_number") or row.get("source_row_number"),
        "reason": row.get("reason"),
        "c3_id": row.get("c3_id"),
        "date_uploaded": row.get("date_uploaded"),
        "unique_db_id": row.get("unique_db_id"),
        "deal_id": row.get("deal_id"),
        "opt_out_medium": row.get("opt_out_medium"),
        "opt_out_contact": row.get("opt_out_contact"),
    }

def write_audit_log(
    rows: Iterable[dict],
    source_sheet_url: str | None = None,
) -> Path | None:
    rows = list(rows)
    if not rows:
        return None

    path = get_audit_log_path()
    run_timestamp = datetime.now(LOCAL_TZ).strftime("%Y-%m-%d %H:%M:%S")

    with path.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=AUDIT_COLUMNS)
        writer.writeheader()
        for row in rows:
            row_copy = dict(row)
            row_copy["source_sheet_url"] = source_sheet_url

            writer.writerow(
                normalize_audit_row(row_copy, run_timestamp)
            )

    return path
