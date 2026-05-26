import hashlib
from dataclasses import dataclass
from typing import Any

import pandas as pd

from c3_config import (
    EXPECTED_COLUMNS,
    COLUMN_MAP,
    REQUIRED_NONBLANK_COLUMNS,
    DATE_COLUMNS,
)


@dataclass
class PreparedSheetData:
    rows: list[dict]
    skipped: list[dict]
    original_row_count: int


def clean_text(value: Any):
    if value is None:
        return None
    text = str(value).strip()
    if text == "":
        return None
    if text.lower() in {"nan", "none", "null"}:
        return None
    return text


def normalize_date_or_raise(value: Any, column_name: str, sheet_row_number: int):
    value = clean_text(value)
    if value is None:
        return None

    # Dates that are intentionally allowed as multi-value strings should NOT be in DATE_COLUMNS.
    # Example: PD_REMOVAL_ACTIVITY_DATE may contain values separated by "|", so keep it as text.
    dt = pd.to_datetime(value, errors="coerce")
    if pd.isna(dt):
        raise ValueError(
            f"invalid date in {column_name}: {value!r}. "
            "Expected format like 2024-02-14 21:29:23."
        )

    return dt.strftime("%Y-%m-%d %H:%M:%S")


def normalize_possible_multi_date_text(value: Any):
    value = clean_text(value)
    if value is None:
        return None

    parts = [p.strip() for p in str(value).split("|")]
    normalized_parts = []

    for part in parts:
        dt = pd.to_datetime(part, errors="coerce")
        if pd.isna(dt):
            normalized_parts.append(part)
        else:
            normalized_parts.append(dt.strftime("%Y-%m-%d %H:%M:%S"))

    return " | ".join(normalized_parts)

def make_skip_log(sheet_row_number: int, category: str, reason: str, record: dict | None = None):
    return {
        "sheet_row_number": sheet_row_number,
        "category": category,
        "reason": reason,
        "unique_db_id": clean_text((record or {}).get("UNIQUE_DB_ID")),
        "deal_id": clean_text((record or {}).get("DEAL_ID")),
        "opt_out_medium": clean_text((record or {}).get("OPT-OUT_MEDIUM")),
        "opt_out_contact": clean_text((record or {}).get("OPT-OUT_CONTACT")),
    }


def normalize_for_dedupe(value: Any):
    if value is None:
        return ""
    text = str(value).strip()
    if text.lower() in {"nan", "none", "null"}:
        return ""

    # Removes hidden line breaks, tabs, and double spaces
    text = " ".join(text.split())

    return text


def build_match_key(sqlite_row: dict) -> str:
    """
    Hash only the source sheet fields, not c3_id/date_uploaded.
    Normalize values first so small spacing differences do not create false new rows.
    """
    parts = []

    for original_col in EXPECTED_COLUMNS:
        db_col = COLUMN_MAP[original_col]
        val = sqlite_row.get(db_col)
        parts.append(normalize_for_dedupe(val))

    joined = "\x1f".join(parts)
    return hashlib.sha256(joined.encode("utf-8")).hexdigest()


def prepare_sheet_records(records: list[dict]) -> PreparedSheetData:
    missing = [c for c in EXPECTED_COLUMNS if c not in records[0].keys()] if records else []
    if missing:
        raise ValueError(
            "Google Sheet is missing expected column(s):\n  - " + "\n  - ".join(missing)
        )

    prepared = []
    skipped = []

    for zero_based_idx, record in enumerate(records, start=0):
        # Header is row 1, first data row is row 2.
        sheet_row_number = zero_based_idx + 2

        # Skip fully blank rows quietly but track them in CSV audit log.
        if all(clean_text(record.get(col)) is None for col in EXPECTED_COLUMNS):
            skipped.append(make_skip_log(
                sheet_row_number,
                "blank_row",
                "Row is fully blank.",
                record,
            ))
            continue

        required_missing = [
            col for col in REQUIRED_NONBLANK_COLUMNS
            if clean_text(record.get(col)) is None
        ]
        if required_missing:
            skipped.append(make_skip_log(
                sheet_row_number,
                "invalid_data",
                "Required field(s) are blank: " + ", ".join(required_missing),
                record,
            ))
            continue

        sqlite_row = {}
        try:
            for original_col in EXPECTED_COLUMNS:
                db_col = COLUMN_MAP[original_col]
                if original_col in DATE_COLUMNS:
                    sqlite_row[db_col] = normalize_date_or_raise(
                        record.get(original_col), original_col, sheet_row_number
                    )
                else:
                    if original_col == "PD_REMOVAL_ACTIVITY_DATE":
                        sqlite_row[db_col] = normalize_possible_multi_date_text(record.get(original_col))
                    else:
                        sqlite_row[db_col] = clean_text(record.get(original_col))
        except ValueError as e:
            skipped.append(make_skip_log(
                sheet_row_number,
                "invalid_data",
                str(e),
                record,
            ))
            continue

        sqlite_row["source_row_number"] = sheet_row_number
        sqlite_row["match_key"] = build_match_key(sqlite_row)
        prepared.append(sqlite_row)

    return PreparedSheetData(rows=prepared, skipped=skipped, original_row_count=len(records))
