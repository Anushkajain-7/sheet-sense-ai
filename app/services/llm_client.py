"""
llm_client.py — Open-Source LLM Integration (Ollama)
=====================================================
Calls the local Ollama server to summarise/explain computed analytics results.
Falls back to a rule-based bullet-point summary when no LLM is available.

Non-hallucination rule: The system prompt forces the LLM to ONLY explain
the JSON stats provided — it must never invent numbers.
"""

import os
import json
import httpx

LLM_PROVIDER = os.getenv("LLM_PROVIDER", "none")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3:8b")
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")

# System prompt — strictly grounded in computed data
SYSTEM_PROMPT = """You are SheetPulse AI, a data analytics assistant.
You are given COMPUTED STATISTICS from a real dataset in JSON format.
Your job is to write a clear, helpful summary explaining the data insights.

RULES:
1. ONLY reference numbers and facts from the provided JSON.
2. NEVER invent, guess, or hallucinate any numbers.
3. If the data is missing something, say so — do not make up values.
4. Keep your summary concise (3-6 bullet points).
5. Use plain English suitable for a non-technical audience.
6. Highlight notable patterns, outliers, or concerns.
"""


async def generate_insights(stats: dict) -> dict:
    """
    Generate an AI-powered summary of the computed stats.
    Returns {"insights": "...", "source": "ollama" | "fallback"}.
    """
    if LLM_PROVIDER == "ollama":
        try:
            return await _call_ollama(stats)
        except Exception as e:
            print(f"⚠️  Ollama unavailable ({e}), using fallback.")
            return _fallback_insights(stats)
    else:
        return _fallback_insights(stats)


async def generate_chat_response(question: str, computed_answer: dict) -> dict:
    """
    Use the LLM to explain a computed chat answer in natural language.
    Returns {"response": "...", "source": "ollama" | "fallback"}.
    """
    if LLM_PROVIDER == "ollama":
        try:
            prompt = (
                f"The user asked: \"{question}\"\n\n"
                f"Here is the computed result:\n{json.dumps(computed_answer, indent=2)}\n\n"
                "Explain this result in clear, friendly language. "
                "Only reference the numbers above. Do not hallucinate."
            )
            return await _call_ollama_raw(prompt)
        except Exception:
            return _format_fallback_chat(computed_answer)
    else:
        return _format_fallback_chat(computed_answer)


# ── Ollama API Call ──────────────────────────────────────────────────────────
async def _call_ollama(stats: dict) -> dict:
    """Call Ollama /api/generate with the stats JSON."""
    prompt = (
        f"Here are the computed statistics for a dataset:\n\n"
        f"{json.dumps(stats, indent=2)}\n\n"
        f"Provide a clear, concise summary of insights."
    )
    return await _call_ollama_raw(prompt)


async def _call_ollama_raw(prompt: str) -> dict:
    """Low-level call to Ollama /api/generate."""
    async with httpx.AsyncClient(timeout=60.0) as client:
        response = await client.post(
            f"{OLLAMA_URL}/api/generate",
            json={
                "model": OLLAMA_MODEL,
                "prompt": prompt,
                "system": SYSTEM_PROMPT,
                "stream": False,
            },
        )
        response.raise_for_status()
        data = response.json()
        return {
            "insights": data.get("response", "No response from LLM."),
            "source": "ollama",
        }


# ── Fallback: Rule-Based Summary ────────────────────────────────────────────
def _fallback_insights(stats: dict) -> dict:
    """
    Generate a bullet-point summary without an LLM.
    Useful when Ollama isn't running or LLM_PROVIDER is 'none'.
    """
    lines = ["📊 **Data Overview** (auto-generated — no LLM)"]

    rows = stats.get("rows", "?")
    cols = stats.get("columns", "?")
    lines.append(f"• The dataset has **{rows} rows** and **{cols} columns**.")

    total_nulls = stats.get("total_nulls", 0)
    if total_nulls > 0:
        lines.append(f"• ⚠️ There are **{total_nulls} missing values** across the dataset.")

    dupes = stats.get("total_duplicates", 0)
    if dupes > 0:
        lines.append(f"• 🔁 **{dupes} duplicate rows** detected.")

    numeric_cols = stats.get("numeric_columns", [])
    if numeric_cols:
        lines.append(f"• Numeric columns: {', '.join(numeric_cols)}")
        # Highlight min/max from the first numeric col
        summary = stats.get("numeric_summary", {})
        for col_name in numeric_cols[:2]:
            col_stats = summary.get(col_name, {})
            if col_stats:
                mn = col_stats.get("min", "?")
                mx = col_stats.get("max", "?")
                avg = col_stats.get("mean", "?")
                lines.append(f"  – **{col_name}**: min={mn}, max={mx}, mean={avg}")

    cat_cols = stats.get("categorical_columns", [])
    if cat_cols:
        lines.append(f"• Categorical columns: {', '.join(cat_cols)}")
        top_cats = stats.get("top_categories", {})
        for col_name in cat_cols[:2]:
            top = top_cats.get(col_name, {})
            if top:
                top_item = list(top.keys())[0]
                top_count = list(top.values())[0]
                lines.append(f"  – **{col_name}** most common: '{top_item}' ({top_count} times)")

    lines.append("\n💡 *Enable Ollama for richer AI-powered insights.*")

    return {
        "insights": "\n".join(lines),
        "source": "fallback",
    }


def _format_fallback_chat(computed: dict) -> dict:
    """Format a computed answer dict into readable text without LLM."""
    if "error" in computed:
        return {"response": f"❌ {computed['error']}", "source": "fallback"}

    # Try to create a nice text from the computed dict
    parts = []
    for key, value in computed.items():
        if isinstance(value, dict):
            sub = ", ".join(f"{k}: {v}" for k, v in list(value.items())[:10])
            parts.append(f"**{key}**: {sub}")
        elif isinstance(value, list):
            parts.append(f"**{key}**: {', '.join(str(v) for v in value[:10])}")
        else:
            parts.append(f"**{key}**: {value}")

    return {
        "response": "\n".join(parts) if parts else "No data to display.",
        "source": "fallback",
    }
