"""Google Sheets history, via MCP or CSV export (Phase 2).

The honest state of this feature:
- There is NO direct Google Sheets API call here, because that needs
  OAuth credentials the user has not set up.
- Two supported routes, in order of preference:
  1. MCP: the v1 MCP server (mcp_server/server.py) exposes
     get_post_history / save_post_draft. A Claude Desktop / Cursor
     setup can call those tools, and they read/write the same
     data/drafts.json this app uses. See docs in ARCHITECTURE.md.
  2. CSV export: if the SHEETS_CSV env var points at a CSV file
     exported from Google Sheets (columns: date,trend,status), this
     module reads it as extra history and can append a row to it.
     That is a real, working fallback -- not a fake Sheets API.
- Otherwise, history is the local data/drafts.json (the default).
"""
import csv
import os

CSV_COLUMNS = ["date", "trend", "status"]


def sheets_csv_path():
    return os.environ.get("SHEETS_CSV", "")


def read_sheets_history():
    """Read rows from the SHEETS_CSV export, or [] when not configured."""
    path = sheets_csv_path()
    if not path or not os.path.exists(path):
        return []
    rows = []
    with open(path, encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            rows.append(
                {
                    "date": row.get("date", ""),
                    "trend": row.get("trend", ""),
                    "status": row.get("status", ""),
                    "source": "google_sheets_csv",
                }
            )
    return rows


def append_sheets_row(draft):
    """Append one draft to the SHEETS_CSV file. Returns True if written."""
    path = sheets_csv_path()
    if not path:
        return False
    exists = os.path.exists(path)
    with open(path, "a", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
        if not exists:
            writer.writeheader()
        writer.writerow(
            {
                "date": draft.get("date", ""),
                "trend": draft.get("trend", ""),
                "status": draft.get("status", ""),
            }
        )
    return True
