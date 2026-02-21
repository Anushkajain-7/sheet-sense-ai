"""
analytics.py — Analytics API Router
=====================================
GET  /api/stats         → Computed statistics for the loaded data
GET  /api/charts/{type} → Generate a chart PNG and return its URL path
POST /api/clean         → Clean the data with specified options
"""

import os
from pathlib import Path

import matplotlib
matplotlib.use("Agg")  # Non-interactive backend — no GUI windows
import matplotlib.pyplot as plt
import pandas as pd
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional

from app.services import sheets_client
from app.services import analytics as analytics_svc

router = APIRouter()

CHARTS_DIR = Path(__file__).resolve().parent.parent / "static" / "charts"
CHARTS_DIR.mkdir(parents=True, exist_ok=True)


# ── Stats endpoint ───────────────────────────────────────────────────────────
@router.get("/stats")
async def get_stats():
    """Return computed statistics for the current DataFrame."""
    try:
        df = sheets_client.get_dataframe()
        stats = analytics_svc.get_basic_stats(df)
        return {"stats": stats}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ── Charts endpoint ─────────────────────────────────────────────────────────
@router.get("/charts/{chart_type}")
async def generate_chart(chart_type: str, column: Optional[str] = None):
    """
    Generate a chart and save as PNG.
    chart_type: "distribution" | "bar" | "pie" | "histogram" | "line"
    column: optional column name (uses first suitable if omitted)
    """
    try:
        df = sheets_client.get_dataframe()
        filename = _generate_chart(df, chart_type, column)
        return {"chart_url": f"/static/charts/{filename}", "chart_type": chart_type}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ── All charts at once ──────────────────────────────────────────────────────
@router.get("/charts")
async def generate_all_charts():
    """Generate standard charts and return all URLs."""
    try:
        df = sheets_client.get_dataframe()
        charts = []

        # Histogram of first numeric column
        numeric_cols = df.select_dtypes(include="number").columns.tolist()
        if numeric_cols:
            fn = _generate_chart(df, "histogram", numeric_cols[0])
            charts.append({"chart_url": f"/static/charts/{fn}", "chart_type": "histogram", "column": numeric_cols[0]})

        # Bar chart of first categorical column
        cat_cols = df.select_dtypes(include=["object", "category"]).columns.tolist()
        if cat_cols:
            fn = _generate_chart(df, "bar", cat_cols[0])
            charts.append({"chart_url": f"/static/charts/{fn}", "chart_type": "bar", "column": cat_cols[0]})

        # Pie chart of second categorical column (or first)
        if len(cat_cols) >= 2:
            fn = _generate_chart(df, "pie", cat_cols[1])
            charts.append({"chart_url": f"/static/charts/{fn}", "chart_type": "pie", "column": cat_cols[1]})
        elif cat_cols:
            fn = _generate_chart(df, "pie", cat_cols[0])
            charts.append({"chart_url": f"/static/charts/{fn}", "chart_type": "pie", "column": cat_cols[0]})

        # Line chart of second numeric column (if available)
        if len(numeric_cols) >= 2:
            fn = _generate_chart(df, "line", numeric_cols[1])
            charts.append({"chart_url": f"/static/charts/{fn}", "chart_type": "line", "column": numeric_cols[1]})

        return {"charts": charts}

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ── Clean endpoint ──────────────────────────────────────────────────────────
class CleanRequest(BaseModel):
    drop_nulls: bool = False
    fill_strategy: Optional[str] = None  # "mean" | "median" | "mode"
    remove_duplicates: bool = False
    remove_outliers: Optional[str] = None  # column name


@router.post("/clean")
async def clean_data(req: CleanRequest):
    """Clean the DataFrame and update it in-memory."""
    try:
        df = sheets_client.get_dataframe()
        options = req.model_dump()
        cleaned, summary = analytics_svc.clean_data(df, options)
        sheets_client.set_dataframe(cleaned)
        return {"status": "cleaned", "summary": summary}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ── Chart generation helpers ────────────────────────────────────────────────
def _generate_chart(df: pd.DataFrame, chart_type: str, column: str = None) -> str:
    """Generate a chart PNG and return the filename."""

    # Auto-pick column if not specified
    if column is None:
        if chart_type in ("histogram", "distribution", "line"):
            cols = df.select_dtypes(include="number").columns.tolist()
            if not cols:
                raise ValueError("No numeric columns available for this chart type.")
            column = cols[0]
        else:
            cols = df.select_dtypes(include=["object", "category"]).columns.tolist()
            if not cols:
                raise ValueError("No categorical columns available for this chart type.")
            column = cols[0]

    if column not in df.columns:
        raise ValueError(f"Column '{column}' not found in data.")

    # Set up dark-themed matplotlib style
    plt.style.use("dark_background")
    fig, ax = plt.subplots(figsize=(8, 5))
    fig.patch.set_facecolor("#1a1a2e")
    ax.set_facecolor("#16213e")

    # Color palette
    colors = ["#e94560", "#0f3460", "#533483", "#e94560", "#16213e",
              "#ffc107", "#00bcd4", "#8bc34a", "#ff5722", "#9c27b0"]

    filename = f"{chart_type}_{column}.png"

    if chart_type == "histogram":
        series = pd.to_numeric(df[column], errors="coerce").dropna()
        ax.hist(series, bins=20, color="#e94560", edgecolor="#0f3460", alpha=0.85)
        ax.set_title(f"Distribution of {column}", fontsize=14, fontweight="bold", color="white")
        ax.set_xlabel(column, color="white")
        ax.set_ylabel("Frequency", color="white")

    elif chart_type == "distribution":
        series = pd.to_numeric(df[column], errors="coerce").dropna()
        ax.hist(series, bins=25, color="#533483", edgecolor="#e94560", alpha=0.8)
        ax.set_title(f"Distribution of {column}", fontsize=14, fontweight="bold", color="white")
        ax.set_xlabel(column, color="white")
        ax.set_ylabel("Count", color="white")

    elif chart_type == "bar":
        counts = df[column].value_counts().head(10)
        bars = ax.bar(counts.index.astype(str), counts.values, color=colors[:len(counts)],
                       edgecolor="#0f3460", alpha=0.9)
        ax.set_title(f"Top Values — {column}", fontsize=14, fontweight="bold", color="white")
        ax.set_xlabel(column, color="white")
        ax.set_ylabel("Count", color="white")
        plt.xticks(rotation=45, ha="right")

    elif chart_type == "pie":
        counts = df[column].value_counts().head(6)
        wedges, texts, autotexts = ax.pie(
            counts.values, labels=counts.index.astype(str),
            autopct="%1.1f%%", colors=colors[:len(counts)],
            textprops={"color": "white", "fontsize": 10},
        )
        ax.set_title(f"Distribution — {column}", fontsize=14, fontweight="bold", color="white")

    elif chart_type == "line":
        series = pd.to_numeric(df[column], errors="coerce").dropna().reset_index(drop=True)
        ax.plot(series, color="#e94560", linewidth=2, marker="o", markersize=3, alpha=0.8)
        ax.fill_between(series.index, series, alpha=0.15, color="#e94560")
        ax.set_title(f"Trend — {column}", fontsize=14, fontweight="bold", color="white")
        ax.set_xlabel("Index", color="white")
        ax.set_ylabel(column, color="white")

    else:
        raise ValueError(f"Unknown chart type: '{chart_type}'")

    ax.tick_params(colors="white")
    plt.tight_layout()
    plt.savefig(str(CHARTS_DIR / filename), dpi=120, bbox_inches="tight",
                facecolor=fig.get_facecolor())
    plt.close(fig)

    return filename
