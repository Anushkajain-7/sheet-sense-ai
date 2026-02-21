"""
analytics.py — Data Analytics & EDA Service
=============================================
Pandas-based analytics: basic stats, column stats, outlier detection,
data cleaning, top categories, and NL question routing.
All numbers are computed here — the LLM never invents data.
"""

import pandas as pd
import numpy as np
from typing import Any


# ── Basic Stats ──────────────────────────────────────────────────────────────
def get_basic_stats(df: pd.DataFrame) -> dict:
    """
    Compute overview statistics for the entire DataFrame.
    Returns dict with shape, dtypes, nulls, duplicates, numeric summary, etc.
    """
    numeric_cols = df.select_dtypes(include="number").columns.tolist()
    categorical_cols = df.select_dtypes(include=["object", "category"]).columns.tolist()

    null_counts = df.isnull().sum().to_dict()
    total_nulls = int(df.isnull().sum().sum())
    total_duplicates = int(df.duplicated().sum())

    # Numeric summary (mean, std, min, max, etc.)
    numeric_summary = {}
    if numeric_cols:
        desc = df[numeric_cols].describe().round(2)
        numeric_summary = desc.to_dict()

    # Top categories for each categorical column
    top_categories = {}
    for col in categorical_cols:
        top_categories[col] = (
            df[col].value_counts().head(5).to_dict()
        )

    return {
        "rows": int(df.shape[0]),
        "columns": int(df.shape[1]),
        "column_names": list(df.columns),
        "dtypes": {col: str(dtype) for col, dtype in df.dtypes.items()},
        "null_counts": {k: int(v) for k, v in null_counts.items()},
        "total_nulls": total_nulls,
        "total_duplicates": total_duplicates,
        "numeric_columns": numeric_cols,
        "categorical_columns": categorical_cols,
        "numeric_summary": numeric_summary,
        "top_categories": top_categories,
    }


# ── Column-level Stats ──────────────────────────────────────────────────────
def get_column_stats(df: pd.DataFrame, col: str) -> dict:
    """Detailed stats for a single column."""
    if col not in df.columns:
        return {"error": f"Column '{col}' not found"}

    series = df[col]
    stats: dict[str, Any] = {
        "column": col,
        "dtype": str(series.dtype),
        "count": int(series.count()),
        "nulls": int(series.isnull().sum()),
        "unique": int(series.nunique()),
    }

    if pd.api.types.is_numeric_dtype(series):
        stats.update({
            "mean": round(float(series.mean()), 2) if series.count() > 0 else None,
            "median": round(float(series.median()), 2) if series.count() > 0 else None,
            "mode": round(float(series.mode().iloc[0]), 2) if len(series.mode()) > 0 else None,
            "std": round(float(series.std()), 2) if series.count() > 1 else None,
            "min": round(float(series.min()), 2) if series.count() > 0 else None,
            "max": round(float(series.max()), 2) if series.count() > 0 else None,
        })
    else:
        top = series.value_counts().head(5).to_dict()
        stats["top_values"] = {str(k): int(v) for k, v in top.items()}

    return stats


# ── Outlier Detection (IQR Method) ──────────────────────────────────────────
def detect_outliers(df: pd.DataFrame, col: str) -> dict:
    """
    Detect outliers in a numeric column using the IQR method.
    Returns dict with bounds and outlier rows count.
    """
    if col not in df.columns:
        return {"error": f"Column '{col}' not found"}

    series = pd.to_numeric(df[col], errors="coerce").dropna()

    if len(series) == 0:
        return {"error": f"No numeric data in column '{col}'"}

    q1 = float(series.quantile(0.25))
    q3 = float(series.quantile(0.75))
    iqr = q3 - q1
    lower_bound = round(q1 - 1.5 * iqr, 2)
    upper_bound = round(q3 + 1.5 * iqr, 2)
    outlier_mask = (series < lower_bound) | (series > upper_bound)

    return {
        "column": col,
        "q1": round(q1, 2),
        "q3": round(q3, 2),
        "iqr": round(iqr, 2),
        "lower_bound": lower_bound,
        "upper_bound": upper_bound,
        "outlier_count": int(outlier_mask.sum()),
        "total_values": int(len(series)),
    }


# ── Data Cleaning ───────────────────────────────────────────────────────────
def clean_data(df: pd.DataFrame, options: dict) -> tuple[pd.DataFrame, dict]:
    """
    Clean the DataFrame based on options dict.
    Supported options:
      - drop_nulls: bool — drop rows with any null
      - fill_strategy: "mean" | "median" | "mode" — fill nulls for numeric cols
      - remove_duplicates: bool — drop duplicate rows
      - remove_outliers: str — column name to remove IQR outliers from

    Returns (cleaned_df, summary_of_changes).
    """
    summary = {"original_shape": df.shape}
    cleaned = df.copy()

    # Remove duplicates
    if options.get("remove_duplicates"):
        before = len(cleaned)
        cleaned = cleaned.drop_duplicates()
        summary["duplicates_removed"] = before - len(cleaned)

    # Handle missing values
    fill_strategy = options.get("fill_strategy")
    if options.get("drop_nulls"):
        before = len(cleaned)
        cleaned = cleaned.dropna()
        summary["rows_dropped_nulls"] = before - len(cleaned)
    elif fill_strategy in ("mean", "median", "mode"):
        numeric_cols = cleaned.select_dtypes(include="number").columns
        nulls_before = int(cleaned[numeric_cols].isnull().sum().sum())
        for col in numeric_cols:
            if fill_strategy == "mean":
                cleaned[col] = cleaned[col].fillna(cleaned[col].mean())
            elif fill_strategy == "median":
                cleaned[col] = cleaned[col].fillna(cleaned[col].median())
            elif fill_strategy == "mode":
                mode_val = cleaned[col].mode()
                if len(mode_val) > 0:
                    cleaned[col] = cleaned[col].fillna(mode_val.iloc[0])
        summary["nulls_filled"] = nulls_before
        summary["fill_strategy"] = fill_strategy

    # Remove outliers from a specific column
    outlier_col = options.get("remove_outliers")
    if outlier_col and outlier_col in cleaned.columns:
        info = detect_outliers(cleaned, outlier_col)
        if "error" not in info:
            series = pd.to_numeric(cleaned[outlier_col], errors="coerce")
            mask = (series >= info["lower_bound"]) & (series <= info["upper_bound"])
            before = len(cleaned)
            cleaned = cleaned[mask | series.isna()]
            summary["outliers_removed"] = before - len(cleaned)
            summary["outlier_column"] = outlier_col

    summary["final_shape"] = cleaned.shape
    return cleaned, summary


# ── Top Categories ───────────────────────────────────────────────────────────
def get_top_categories(df: pd.DataFrame, col: str, n: int = 10) -> dict:
    """Value counts for a categorical column, top n."""
    if col not in df.columns:
        return {"error": f"Column '{col}' not found"}

    counts = df[col].value_counts().head(n)
    return {
        "column": col,
        "counts": {str(k): int(v) for k, v in counts.items()},
        "total_unique": int(df[col].nunique()),
    }


# ── Null Analysis ────────────────────────────────────────────────────────────
def get_null_analysis(df: pd.DataFrame) -> dict:
    """Per-column null counts and percentages."""
    null_counts = df.isnull().sum()
    null_pct = (null_counts / len(df) * 100).round(2)
    return {
        col: {"count": int(null_counts[col]), "percent": float(null_pct[col])}
        for col in df.columns
    }


# ── Correlation Matrix ──────────────────────────────────────────────────────
def get_correlation(df: pd.DataFrame) -> dict:
    """Correlation matrix for numeric columns."""
    numeric = df.select_dtypes(include="number")
    if numeric.empty:
        return {"error": "No numeric columns"}
    corr = numeric.corr().round(3)
    return corr.to_dict()
