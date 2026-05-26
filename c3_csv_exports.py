import csv
import sqlite3
from datetime import datetime
from pathlib import Path

from c3_config import LOCAL_TZ, TABLE_NAME, COLUMN_MAP
from c3_paths import get_app_base_dir


EXCLUDED_EXPORT_COLUMNS = {
    "match_key",
    "source_sheet_url",
    "source_worksheet_name",
    "source_row_number",
}

DB_TO_ORIGINAL_COLUMN_MAP = {
    db_col: original_col
    for original_col, db_col in COLUMN_MAP.items()
}


def get_opt_out_export_dir() -> Path:
    export_dir = get_app_base_dir() / "csv_exports"
    export_dir.mkdir(parents=True, exist_ok=True)
    return export_dir


def normalize_medium(value):
    if value is None:
        return ""
    return str(value).strip().lower()


def get_export_group(opt_out_medium):
    medium = normalize_medium(opt_out_medium)

    if medium == "phone":
        return "phone"

    if medium == "email":
        return "email"

    if medium in {"direct mail", "mailing address"}:
        return "address"

    return None


def generate_opt_out_medium_csvs(db_path: str):
    export_dir = get_opt_out_export_dir()
    date_prefix = datetime.now(LOCAL_TZ).strftime("%Y-%m-%d")

    output_paths = {
        "phone": export_dir / f"{date_prefix}-c3-phone.csv",
        "email": export_dir / f"{date_prefix}-c3-email.csv",
        "address": export_dir / f"{date_prefix}-c3-address.csv",
    }

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row

    try:
        rows = conn.execute(f'SELECT * FROM "{TABLE_NAME}"').fetchall()

        if not rows:
            return {}

        db_columns = [
            col for col in rows[0].keys()
            if col not in EXCLUDED_EXPORT_COLUMNS
        ]

        export_columns = [
            DB_TO_ORIGINAL_COLUMN_MAP.get(col, col)
            for col in db_columns
        ]

        grouped_rows = {
            "phone": [],
            "email": [],
            "address": [],
        }

        for row in rows:
            group = get_export_group(row["opt_out_medium"])
            if group:
                grouped_rows[group].append(row)

        created_files = {}

        for group, group_rows in grouped_rows.items():
            if not group_rows:
                continue

            path = output_paths[group]

            with path.open("w", newline="", encoding="utf-8-sig") as f:
                writer = csv.DictWriter(f, fieldnames=export_columns)
                writer.writeheader()

                for row in group_rows:
                    writer.writerow({
                        DB_TO_ORIGINAL_COLUMN_MAP.get(col, col): row[col]
                        for col in db_columns
                    })
                    
            created_files[group] = path

        return created_files

    finally:
        conn.close()