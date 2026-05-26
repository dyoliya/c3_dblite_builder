from pathlib import Path
from zoneinfo import ZoneInfo

# Use Houston time for date_uploaded since the tool is operated locally.
LOCAL_TZ = ZoneInfo("America/Chicago")

TOOL_PREFIX = "c3"
TABLE_NAME = "c3_opt_outs"

CREDENTIALS_DIR_NAME = "credentials"
SERVICE_ACCOUNT_FILENAME = "service_account.json"

EXPECTED_COLUMNS = [
    "UNIQUE_DB_ID",
    "DEAL_ID",
    "CONTACT_PERSON",
    "PD_REMOVAL_ACTIVITY_DATE",
    "METHOD_OF_OPT-OUT_REQUEST",
    "OPT-OUT_MEDIUM",
    "OPT-OUT_CONTACT",
    "OPT-OUT_ENTRY_DATE",
    "CONTACT_INFO_REMOVED_FROM_DB_DATE",
    "SOURCE_OF_LIST",
    "MARKETING_MEDIUM",
    "DEAL_STATUS",
    "ACTIVITY",
    "Category",
    "Notes",
]

# Friendly SQLite field names.
COLUMN_MAP = {
    "UNIQUE_DB_ID": "unique_db_id",
    "DEAL_ID": "deal_id",
    "CONTACT_PERSON": "contact_person",
    "PD_REMOVAL_ACTIVITY_DATE": "pd_removal_activity_date",
    "METHOD_OF_OPT-OUT_REQUEST": "method_of_opt_out_request",
    "OPT-OUT_MEDIUM": "opt_out_medium",
    "OPT-OUT_CONTACT": "opt_out_contact",
    "OPT-OUT_ENTRY_DATE": "opt_out_entry_date",
    "CONTACT_INFO_REMOVED_FROM_DB_DATE": "contact_info_removed_from_db_date",
    "SOURCE_OF_LIST": "source_of_list",
    "MARKETING_MEDIUM": "marketing_medium",
    "DEAL_STATUS": "deal_status",
    "ACTIVITY": "activity",
    "Category": "category",
    "Notes": "notes",
}

REQUIRED_NONBLANK_COLUMNS = ["OPT-OUT_MEDIUM", "OPT-OUT_CONTACT"]
DATE_COLUMNS = [
    "OPT-OUT_ENTRY_DATE",
    "CONTACT_INFO_REMOVED_FROM_DB_DATE",
]

MARKER_COLUMNS = ["c3_id", "date_uploaded"]
