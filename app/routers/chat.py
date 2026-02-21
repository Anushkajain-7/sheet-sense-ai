"""
chat.py — Chat & Insights API Router
======================================
POST /api/chat     → Natural language question about the data
POST /api/insights → LLM-powered (or fallback) summary of computed stats
"""

import time
import datetime
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.services import sheets_client, analytics as analytics_svc
from app.services import llm_client, chat_engine

router = APIRouter()


class ChatRequest(BaseModel):
    question: str


@router.post("/chat")
async def chat_with_data(req: ChatRequest):
    """
    Accept a natural language question, route it to safe analytics functions,
    optionally enhance with LLM, and log the interaction.
    """
    if not req.question.strip():
        raise HTTPException(status_code=400, detail="Question cannot be empty.")

    start_time = time.time()

    try:
        df = sheets_client.get_dataframe()

        # Step 1: Route question to computed analytics
        computed = chat_engine.route_question(df, req.question)

        # Step 2: Optionally enhance with LLM explanation
        llm_response = await llm_client.generate_chat_response(req.question, computed)

        elapsed_ms = int((time.time() - start_time) * 1000)

        # Step 3: Log to Google Sheets
        answer_summary = llm_response.get("response", "")[:500]  # Truncate for log
        sheets_client.write_log({
            "timestamp": datetime.datetime.now().isoformat(),
            "question": req.question,
            "answer_summary": answer_summary,
            "sheet_name": sheets_client.get_meta().get("title", "unknown"),
            "processing_time_ms": elapsed_ms,
            "source": "chat",
        })

        return {
            "question": req.question,
            "computed_result": computed,
            "response": llm_response.get("response", answer_summary),
            "source": llm_response.get("source", "fallback"),
            "processing_time_ms": elapsed_ms,
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/insights")
async def generate_insights():
    """
    Generate AI insights for the current dataset.
    Computes all stats first, then passes to LLM (or fallback).
    """
    start_time = time.time()

    try:
        df = sheets_client.get_dataframe()
        stats = analytics_svc.get_basic_stats(df)

        # Call LLM (or fallback)
        result = await llm_client.generate_insights(stats)
        elapsed_ms = int((time.time() - start_time) * 1000)

        # Log the insight generation
        sheets_client.write_log({
            "timestamp": datetime.datetime.now().isoformat(),
            "question": "[Generate AI Insights]",
            "answer_summary": result.get("insights", "")[:500],
            "sheet_name": sheets_client.get_meta().get("title", "unknown"),
            "processing_time_ms": elapsed_ms,
            "source": "insights",
        })

        return {
            "insights": result.get("insights", ""),
            "source": result.get("source", "fallback"),
            "processing_time_ms": elapsed_ms,
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
