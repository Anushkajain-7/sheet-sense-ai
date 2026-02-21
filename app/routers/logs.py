"""
logs.py — Logs API Router
===========================
GET /api/logs → Fetch recent query logs from the Logs tab
"""

from fastapi import APIRouter, HTTPException
from app.services import sheets_client

router = APIRouter()


@router.get("/logs")
async def get_logs(n: int = 50):
    """Return the most recent n log entries from the Logs tab."""
    try:
        logs = sheets_client.get_logs(n)
        return {"logs": logs, "count": len(logs)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
