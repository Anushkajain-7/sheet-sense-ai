"""
sheets.py — Sheets API Router
================================
POST /api/connect  → Connect to Google Sheet and load data
GET  /api/preview  → Preview first N rows of loaded data
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional

from app.services import sheets_client

router = APIRouter()


class ConnectRequest(BaseModel):
    spreadsheet_id: str
    tab_name: str = "Data"
    range: Optional[str] = None   # reserved for future use


@router.post("/connect")
async def connect_sheet(req: ConnectRequest):
    """Validate and connect to a Google Sheet, loading its data."""
    try:
        meta = sheets_client.connect(req.spreadsheet_id, req.tab_name)
        return {"status": "connected", "meta": meta}
    except (ValueError, FileNotFoundError) as e:
        raise HTTPException(status_code=400, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/preview")
async def preview_data(n: int = 10):
    """Return the first n rows of the loaded DataFrame."""
    try:
        rows = sheets_client.get_preview(n)
        meta = sheets_client.get_meta()
        return {"rows": rows, "meta": meta}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
