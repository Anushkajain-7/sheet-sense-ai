"""
sheets_client.py — Google Sheets Integration
=============================================
Handles connecting to a Google Sheet via service account,
reading data into a pandas DataFrame, writing logs to a "Logs" tab,
and providing a CSV fallback when credentials are unavailable.
"""

import os
import datetime
from pathlib import Path
from typing import Optional

import pandas as pd

# Google Sheets libraries (optional — gracefully degrade if missing)
try:
    import gspread
    from google.oauth2.service_account import Credentials
    GSPREAD_AVAILABLE = True
except ImportError:
    GSPREAD_AVAILABLE = False


# ── Module-level state ───────────────────────────────────────────────────────
_client: Optional[object] = None       # gspread.Client
_spreadsheet: Optional[object] = None  # gspread.Spreadsheet
_dataframe: Optional[pd.DataFrame] = None
_sheet_meta: dict = {}                 # stores spreadsheet_id, tab, title, etc.

SAMPLE_CSV = Path(__file__).resolve().parent.parent.parent / "data" / "sample.csv"


# ── Helper: get authorised gspread client ────────────────────────────────────
def _get_client():
    """Return an authorised gspread client using the service account JSON."""
    global _client
    if _client is not None:
        return _client

    creds_path = os.getenv("GOOGLE_APPLICATION_CREDENTIALS", "credentials/service_account.json")
    if not Path(creds_path).exists():
        raise FileNotFoundError(
            f"Service account JSON not found at '{creds_path}'. "
            "Place your credentials file there or set GOOGLE_APPLICATION_CREDENTIALS in .env."
        )

    scopes = [
        "https://www.googleapis.com/auth/spreadsheets",
        "https://www.googleapis.com/auth/drive",
    ]
    creds = Credentials.from_service_account_file(creds_path, scopes=scopes)
    _client = gspread.authorize(creds)
    return _client


# ── Connect to a Google Sheet ────────────────────────────────────────────────
def connect(spreadsheet_id: str, tab_name: str) -> dict:
    """
    Open a Google Sheet by ID, read the specified tab into a DataFrame.
    Returns metadata dict: {title, tab, rows, cols, columns}.
    Falls back to sample CSV if credentials are missing or ID is 'sample'.
    """
    global _spreadsheet, _dataframe, _sheet_meta

    # Explicit sample mode — always load CSV
    if spreadsheet_id.lower().strip() in ("sample", "demo", ""):
        return _load_sample_csv()

    # Fallback: no gspread or no creds → load sample CSV
    if not GSPREAD_AVAILABLE or not Path(
        os.getenv("GOOGLE_APPLICATION_CREDENTIALS", "credentials/service_account.json")
    ).exists():
        return _load_sample_csv()

    try:
        client = _get_client()
        _spreadsheet = client.open_by_key(spreadsheet_id)
        worksheet = _spreadsheet.worksheet(tab_name)

        # Use get_all_values for robust loading (handles empty cells better)
        all_values = worksheet.get_all_values()

        if len(all_values) < 2:
            # Empty sheet or only headers — load sample as fallback
            return _load_sample_csv()

        headers = all_values[0]
        rows = all_values[1:]
        _dataframe = pd.DataFrame(rows, columns=headers)

        # Replace empty strings with NaN for proper null handling
        _dataframe.replace("", pd.NA, inplace=True)

        # Try to convert numeric columns
        for col in _dataframe.columns:
            _dataframe[col] = pd.to_numeric(_dataframe[col], errors="ignore")

        _sheet_meta = {
            "title": _spreadsheet.title,
            "tab": tab_name,
            "rows": len(_dataframe),
            "cols": len(_dataframe.columns),
            "columns": list(_dataframe.columns),
            "source": "google_sheets",
        }
        return _sheet_meta

    except gspread.exceptions.SpreadsheetNotFound:
        raise ValueError(
            f"Spreadsheet with ID '{spreadsheet_id}' not found. "
            "Make sure the sheet is shared with the service account email."
        )
    except gspread.exceptions.WorksheetNotFound:
        raise ValueError(f"Tab '{tab_name}' does not exist in the spreadsheet.")
    except Exception as e:
        raise RuntimeError(f"Google Sheets connection error: {e}")


# ── Load sample CSV as fallback ──────────────────────────────────────────────
def _load_sample_csv() -> dict:
    """Load the bundled sample CSV as if it were a Google Sheet."""
    global _dataframe, _sheet_meta

    if not SAMPLE_CSV.exists():
        raise FileNotFoundError("Sample CSV not found in /data/sample.csv")

    _dataframe = pd.read_csv(SAMPLE_CSV)
    _sheet_meta = {
        "title": "Sample Dataset (offline mode)",
        "tab": "sample.csv",
        "rows": len(_dataframe),
        "cols": len(_dataframe.columns),
        "columns": list(_dataframe.columns),
        "source": "sample_csv",
    }
    return _sheet_meta


# ── Get current DataFrame ────────────────────────────────────────────────────
def get_dataframe() -> pd.DataFrame:
    """Return the currently loaded DataFrame, or load sample CSV if none loaded."""
    global _dataframe
    if _dataframe is None:
        _load_sample_csv()
    return _dataframe.copy()


def set_dataframe(df: pd.DataFrame):
    """Replace the current DataFrame (e.g., after cleaning)."""
    global _dataframe
    _dataframe = df


# ── Preview rows ─────────────────────────────────────────────────────────────
def get_preview(n: int = 10) -> list[dict]:
    """Return the first n rows as a list of dicts."""
    df = get_dataframe()
    # Convert NaN to None for JSON serialisation
    return df.head(n).where(df.head(n).notna(), None).to_dict(orient="records")


# ── Sheet metadata ───────────────────────────────────────────────────────────
def get_meta() -> dict:
    """Return metadata about the connected sheet."""
    return _sheet_meta.copy()


# ── Write a log row to the Logs tab ─────────────────────────────────────────
def write_log(log_row: dict) -> bool:
    """
    Append a log row to the 'Logs' tab.
    Auto-creates the tab if it doesn't exist.
    Returns True on success, False on fallback (no Sheets connection).
    """
    logs_tab = os.getenv("LOGS_TAB", "Logs")

    if _spreadsheet is None:
        # No Sheets connection — silently skip
        return False

    try:
        try:
            ws = _spreadsheet.worksheet(logs_tab)
        except Exception:
            # Auto-create the Logs tab with header row
            ws = _spreadsheet.add_worksheet(title=logs_tab, rows=1000, cols=10)
            headers = ["timestamp", "question", "answer_summary", "sheet_name",
                        "processing_time_ms", "source"]
            ws.append_row(headers)

        row_values = [
            log_row.get("timestamp", datetime.datetime.now().isoformat()),
            log_row.get("question", ""),
            log_row.get("answer_summary", ""),
            log_row.get("sheet_name", _sheet_meta.get("title", "")),
            log_row.get("processing_time_ms", 0),
            log_row.get("source", "chat"),
        ]
        ws.append_row(row_values)
        return True

    except Exception as e:
        print(f"⚠️  Failed to write log: {e}")
        return False


# ── Read recent logs from the Logs tab ───────────────────────────────────────
def get_logs(n: int = 50) -> list[dict]:
    """
    Read the last n rows from the Logs tab.
    Returns list of dicts with log columns.
    """
    logs_tab = os.getenv("LOGS_TAB", "Logs")

    if _spreadsheet is None:
        return []

    try:
        ws = _spreadsheet.worksheet(logs_tab)
        all_values = ws.get_all_values()

        if len(all_values) <= 1:
            return []  # Only header row or empty

        headers = all_values[0]
        rows = all_values[1:]  # Skip header

        # Take last n rows, reversed so newest first
        recent = rows[-n:][::-1]

        return [dict(zip(headers, row)) for row in recent]

    except Exception:
        return []
