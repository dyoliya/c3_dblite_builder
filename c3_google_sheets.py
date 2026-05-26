from pathlib import Path

import gspread
from gspread.exceptions import WorksheetNotFound

from c3_config import MARKER_COLUMNS, SERVICE_ACCOUNT_FILENAME, CREDENTIALS_DIR_NAME
from c3_paths import get_app_base_dir


def get_service_account_path() -> Path:
    return get_app_base_dir() / CREDENTIALS_DIR_NAME / SERVICE_ACCOUNT_FILENAME


def get_gspread_client():
    service_account_path = get_service_account_path()
    if not service_account_path.exists():
        raise FileNotFoundError(
            f"Missing Google service account file:\n{service_account_path}\n\n"
            "Create a credentials folder beside the app and place service_account.json there. "
            "Also share the Google Sheet with the service account email."
        )
    return gspread.service_account(filename=str(service_account_path))


def open_worksheet_by_url(sheet_url: str, worksheet_name: str | None = None):
    client = get_gspread_client()
    spreadsheet = client.open_by_url(sheet_url)
    if worksheet_name and worksheet_name.strip():
        try:
            worksheet = spreadsheet.worksheet(worksheet_name.strip())
        except WorksheetNotFound as exc:
            raise ValueError(f"Worksheet not found: {worksheet_name}") from exc
    else:
        worksheet = spreadsheet.sheet1
    return spreadsheet, worksheet


def read_sheet_records(sheet_url: str, worksheet_name: str | None = None):
    spreadsheet, worksheet = open_worksheet_by_url(sheet_url, worksheet_name)
    records = worksheet.get_all_records(default_blank="")
    return spreadsheet, worksheet, records


def ensure_marker_columns(worksheet):
    headers = worksheet.row_values(1)
    changed = False

    for marker in MARKER_COLUMNS:
        if marker not in headers:
            headers.append(marker)
            changed = True

    if changed:
        worksheet.update("1:1", [headers])

    return {header: idx + 1 for idx, header in enumerate(headers)}


def update_sheet_markers(worksheet, marker_rows: list[dict]):
    """
    marker_rows item: {source_row_number, c3_id, date_uploaded}
    Writes c3_id and date_uploaded back to the same Google Sheet rows.
    """
    if not marker_rows:
        return 0

    header_map = ensure_marker_columns(worksheet)
    c3_col = header_map["c3_id"]
    date_col = header_map["date_uploaded"]

    updates = []
    for marker in marker_rows:
        row_num = int(marker["source_row_number"])
        updates.append({
            "range": gspread.utils.rowcol_to_a1(row_num, c3_col),
            "values": [[marker["c3_id"]]],
        })
        updates.append({
            "range": gspread.utils.rowcol_to_a1(row_num, date_col),
            "values": [[marker["date_uploaded"]]],
        })

    worksheet.batch_update(updates, value_input_option="USER_ENTERED")
    return len(marker_rows)
