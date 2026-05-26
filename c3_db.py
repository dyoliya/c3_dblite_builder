import sqlite3
from datetime import datetime

from c3_config import COLUMN_MAP, EXPECTED_COLUMNS, LOCAL_TZ


def sqlite_quote_identifier(name: str) -> str:
    return '"' + str(name).replace('"', '""') + '"'


def connect_sqlite(db_path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    return conn


def ensure_c3_table(conn: sqlite3.Connection, table_name: str):
    data_columns_sql = ",\n            ".join(
        f'{sqlite_quote_identifier(COLUMN_MAP[col])} TEXT'
        for col in EXPECTED_COLUMNS
    )

    conn.execute(f"""
        CREATE TABLE IF NOT EXISTS {sqlite_quote_identifier(table_name)} (
            c3_id TEXT PRIMARY KEY,
            date_uploaded TEXT,
            match_key TEXT UNIQUE,
            source_sheet_url TEXT,
            source_worksheet_name TEXT,
            source_row_number INTEGER,
            {data_columns_sql}
        )
    """)
    conn.commit()


def get_next_c3_sequence(conn: sqlite3.Connection, table_name: str, start_at: int = 1) -> int:
    cur = conn.cursor()
    cur.execute(f"""
        SELECT MAX(CAST(SUBSTR(c3_id, 4) AS INTEGER))
        FROM {sqlite_quote_identifier(table_name)}
        WHERE c3_id IS NOT NULL
          AND c3_id GLOB 'c3-[0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9]'
    """)
    row = cur.fetchone()
    if not row or row[0] is None:
        return start_at
    return max(int(row[0]) + 1, start_at)


def load_existing_by_hash(conn: sqlite3.Connection, table_name: str) -> dict:
    cur = conn.cursor()
    cur.execute(f"""
        SELECT match_key, c3_id, date_uploaded
        FROM {sqlite_quote_identifier(table_name)}
        WHERE match_key IS NOT NULL
    """)
    return {
        match_key: {"c3_id": c3_id, "date_uploaded": date_uploaded}
        for match_key, c3_id, date_uploaded in cur.fetchall()
    }


def insert_unique_c3_rows(
    conn: sqlite3.Connection,
    table_name: str,
    rows: list[dict],
    sheet_url: str,
    worksheet_name: str,
    progress_callback=None,
):
    date_uploaded = datetime.now(LOCAL_TZ).strftime("%Y-%m-%d")
    existing = load_existing_by_hash(conn, table_name)
    next_seq = get_next_c3_sequence(conn, table_name)

    inserted = []
    duplicates = []
    seen_in_current_batch = {}

    total = len(rows)
    insert_cols = [
        "c3_id",
        "date_uploaded",
        "match_key",
        "source_sheet_url",
        "source_worksheet_name",
        "source_row_number",
    ] + [COLUMN_MAP[col] for col in EXPECTED_COLUMNS]

    placeholders = ", ".join(["?"] * len(insert_cols))
    insert_sql = f"""
        INSERT INTO {sqlite_quote_identifier(table_name)} (
            {", ".join(sqlite_quote_identifier(c) for c in insert_cols)}
        ) VALUES ({placeholders})
    """

    to_insert_params = []

    for idx, row in enumerate(rows, start=1):
        match_key = row["match_key"]

        if match_key in existing:
            duplicates.append({
                "source_row_number": row["source_row_number"],
                "sheet_row_number": row["source_row_number"],
                "category": "duplicate",
                "c3_id": existing[match_key]["c3_id"],
                "date_uploaded": existing[match_key]["date_uploaded"],
                "reason": "Already exists in database.",
                "unique_db_id": row.get("unique_db_id"),
                "deal_id": row.get("deal_id"),
                "opt_out_medium": row.get("opt_out_medium"),
                "opt_out_contact": row.get("opt_out_contact"),
            })
        elif match_key in seen_in_current_batch:
            duplicates.append({
                "source_row_number": row["source_row_number"],
                "sheet_row_number": row["source_row_number"],
                "category": "duplicate",
                "c3_id": seen_in_current_batch[match_key]["c3_id"],
                "date_uploaded": seen_in_current_batch[match_key]["date_uploaded"],
                "reason": "Duplicate within current sheet run.",
                "unique_db_id": row.get("unique_db_id"),
                "deal_id": row.get("deal_id"),
                "opt_out_medium": row.get("opt_out_medium"),
                "opt_out_contact": row.get("opt_out_contact"),
            })
        else:
            c3_id = f"c3-{next_seq:08d}"
            next_seq += 1
            seen_in_current_batch[match_key] = {"c3_id": c3_id, "date_uploaded": date_uploaded}

            row_for_insert = {
                "c3_id": c3_id,
                "date_uploaded": date_uploaded,
                "match_key": match_key,
                "source_sheet_url": sheet_url,
                "source_worksheet_name": worksheet_name,
                "source_row_number": row["source_row_number"],
            }
            for original_col in EXPECTED_COLUMNS:
                row_for_insert[COLUMN_MAP[original_col]] = row.get(COLUMN_MAP[original_col])

            to_insert_params.append(tuple(row_for_insert.get(col) for col in insert_cols))
            inserted.append({
                "source_row_number": row["source_row_number"],
                "c3_id": c3_id,
                "date_uploaded": date_uploaded,
            })

        if progress_callback:
            progress_callback(idx / total if total else 1)

    if to_insert_params:
        conn.executemany(insert_sql, to_insert_params)
        conn.commit()

    return {
        "inserted": inserted,
        "duplicates": duplicates,
        "inserted_count": len(inserted),
        "duplicate_count": len(duplicates),
        "date_uploaded": date_uploaded,
    }
