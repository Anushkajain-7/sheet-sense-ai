"""
chat_engine.py — Natural Language Question Router
===================================================
Maps user questions to safe, predefined analytics functions.
No arbitrary code execution — only calls analytics.py functions.
"""

import re
import pandas as pd
from app.services import analytics


# ── Handler Functions ────────────────────────────────────────────────────────
def _handle_nulls(df: pd.DataFrame, question: str) -> dict:
    """Return null analysis for all columns."""
    null_info = analytics.get_null_analysis(df)
    total = sum(v["count"] for v in null_info.values())
    return {
        "intent": "null_analysis",
        "question": question,
        "total_missing": total,
        "per_column": null_info,
    }


def _handle_duplicates(df: pd.DataFrame, question: str) -> dict:
    """Return duplicate row count."""
    dup_count = int(df.duplicated().sum())
    return {
        "intent": "duplicates",
        "question": question,
        "duplicate_rows": dup_count,
        "total_rows": len(df),
        "percentage": round(dup_count / len(df) * 100, 2) if len(df) > 0 else 0,
    }


def _handle_top_categories(df: pd.DataFrame, question: str) -> dict:
    """Top categories for the first categorical column, or a named one."""
    col = _extract_column_name(df, question, prefer_type="categorical")
    if col is None:
        return {"intent": "top_categories", "error": "No categorical column found."}

    # Extract N from "top N" pattern
    n = 5
    match = re.search(r"top\s+(\d+)", question.lower())
    if match:
        n = int(match.group(1))

    result = analytics.get_top_categories(df, col, n=n)
    result["intent"] = "top_categories"
    result["question"] = question
    return result


def _handle_stats(df: pd.DataFrame, question: str) -> dict:
    """Statistical summary — either full or for a specific column."""
    col = _extract_column_name(df, question, prefer_type="numeric")
    if col:
        result = analytics.get_column_stats(df, col)
        result["intent"] = "column_stats"
    else:
        result = analytics.get_basic_stats(df)
        result["intent"] = "basic_stats"
    result["question"] = question
    return result


def _handle_outliers(df: pd.DataFrame, question: str) -> dict:
    """Outlier detection for a numeric column."""
    col = _extract_column_name(df, question, prefer_type="numeric")
    if col is None:
        numeric_cols = df.select_dtypes(include="number").columns.tolist()
        col = numeric_cols[0] if numeric_cols else None

    if col is None:
        return {"intent": "outliers", "error": "No numeric column available."}

    result = analytics.detect_outliers(df, col)
    result["intent"] = "outliers"
    result["question"] = question
    return result


def _handle_cleaning_suggestions(df: pd.DataFrame, question: str) -> dict:
    """Suggest data cleaning steps based on data quality."""
    suggestions = []

    null_info = analytics.get_null_analysis(df)
    cols_with_nulls = [c for c, v in null_info.items() if v["count"] > 0]
    if cols_with_nulls:
        suggestions.append(
            f"🔹 Fill or drop missing values in: {', '.join(cols_with_nulls)}"
        )

    dup_count = int(df.duplicated().sum())
    if dup_count > 0:
        suggestions.append(f"🔹 Remove {dup_count} duplicate rows")

    for col in df.select_dtypes(include="number").columns:
        out = analytics.detect_outliers(df, col)
        if out.get("outlier_count", 0) > 0:
            suggestions.append(
                f"🔹 Review {out['outlier_count']} outliers in '{col}' "
                f"(bounds: {out['lower_bound']}–{out['upper_bound']})"
            )

    if not suggestions:
        suggestions.append("✅ Data looks clean! No obvious issues detected.")

    return {
        "intent": "cleaning_suggestions",
        "question": question,
        "suggestions": suggestions,
    }


def _handle_shape(df: pd.DataFrame, question: str) -> dict:
    """Return dataset shape."""
    return {
        "intent": "shape",
        "question": question,
        "rows": len(df),
        "columns": len(df.columns),
        "column_names": list(df.columns),
    }


def _handle_dtypes(df: pd.DataFrame, question: str) -> dict:
    """Return data types of all columns."""
    return {
        "intent": "dtypes",
        "question": question,
        "dtypes": {col: str(dtype) for col, dtype in df.dtypes.items()},
    }


def _handle_correlation(df: pd.DataFrame, question: str) -> dict:
    """Return correlation matrix for numeric columns."""
    result = analytics.get_correlation(df)
    if isinstance(result, dict) and "error" not in result:
        return {
            "intent": "correlation",
            "question": question,
            "correlation": result,
        }
    result["intent"] = "correlation"
    result["question"] = question
    return result


# ── Utility: column name extraction from question ───────────────────────────
def _extract_column_name(
    df: pd.DataFrame, question: str, prefer_type: str = "any"
) -> str | None:
    """
    Try to extract a column name mentioned in the user's question.
    Falls back to the first column of the preferred type.
    """
    q_lower = question.lower()
    candidates = list(df.columns)

    for col in candidates:
        if col.lower() in q_lower:
            return col

    if prefer_type == "numeric":
        numeric = df.select_dtypes(include="number").columns.tolist()
        return numeric[0] if numeric else None
    elif prefer_type == "categorical":
        cats = df.select_dtypes(include=["object", "category"]).columns.tolist()
        return cats[0] if cats else None

    return None


# ── Intent patterns (defined AFTER handler functions) ────────────────────────
INTENT_PATTERNS = [
    {
        "keywords": r"(null|missing|na\b|nan|empty)",
        "handler": _handle_nulls,
        "description": "Null / missing value analysis",
    },
    {
        "keywords": r"(duplicate|dupes|repeated)",
        "handler": _handle_duplicates,
        "description": "Duplicate row detection",
    },
    {
        "keywords": r"(top|most common|frequent|popular|category|categories)",
        "handler": _handle_top_categories,
        "description": "Top categories by count",
    },
    {
        "keywords": r"(stat|summary|describe|mean|median|average|std|overview)",
        "handler": _handle_stats,
        "description": "Statistical summary",
    },
    {
        "keywords": r"(outlier|iqr|anomal)",
        "handler": _handle_outliers,
        "description": "Outlier detection (IQR)",
    },
    {
        "keywords": r"(clean|cleaning|fix|suggest)",
        "handler": _handle_cleaning_suggestions,
        "description": "Cleaning suggestions",
    },
    {
        "keywords": r"(shape|size|row|column|dimension)",
        "handler": _handle_shape,
        "description": "Dataset shape",
    },
    {
        "keywords": r"(type|dtype|data type)",
        "handler": _handle_dtypes,
        "description": "Column data types",
    },
    {
        "keywords": r"(correlat)",
        "handler": _handle_correlation,
        "description": "Correlation analysis",
    },
]


# ── Main router ──────────────────────────────────────────────────────────────
def route_question(df: pd.DataFrame, question: str) -> dict:
    """
    Analyse the user's question and route it to the appropriate
    analytics function. Returns a computed result dict.
    """
    q_lower = question.lower().strip()

    for pattern in INTENT_PATTERNS:
        if re.search(pattern["keywords"], q_lower):
            return pattern["handler"](df, question)

    # Default: return basic stats
    return _handle_stats(df, question)
