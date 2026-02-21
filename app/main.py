"""
SheetPulse AI — Main FastAPI Application
=========================================
Entry point: mounts static files, configures Jinja2 templates, includes routers,
and serves HTML pages.
"""

import os
from pathlib import Path
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from dotenv import load_dotenv

# Load environment variables from .env
load_dotenv()

# ── paths ────────────────────────────────────────────────────────────────────
BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
TEMPLATES_DIR = BASE_DIR / "templates"
CHARTS_DIR = STATIC_DIR / "charts"

# Ensure charts directory exists
CHARTS_DIR.mkdir(parents=True, exist_ok=True)


# ── lifespan (startup / shutdown) ────────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Run startup and shutdown logic."""
    print("🚀 SheetPulse AI is starting up …")
    yield
    print("👋 SheetPulse AI shutting down …")


# ── FastAPI app ──────────────────────────────────────────────────────────────
app = FastAPI(
    title="SheetPulse AI",
    description="LLM-powered Google Sheet Assistant & Analytics Dashboard",
    version="1.0.0",
    lifespan=lifespan,
)

# Mount static files
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

# Jinja2 templates
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

# ── Import and include routers ───────────────────────────────────────────────
from app.routers import sheets, analytics, chat, logs  # noqa: E402

app.include_router(sheets.router, prefix="/api", tags=["Sheets"])
app.include_router(analytics.router, prefix="/api", tags=["Analytics"])
app.include_router(chat.router, prefix="/api", tags=["Chat"])
app.include_router(logs.router, prefix="/api", tags=["Logs"])


# ── HTML page routes ─────────────────────────────────────────────────────────
@app.get("/")
async def home_page(request: Request):
    """Home / Connect page."""
    return templates.TemplateResponse("home.html", {"request": request})


@app.get("/dashboard")
async def dashboard_page(request: Request):
    """Analytics dashboard page."""
    return templates.TemplateResponse("dashboard.html", {"request": request})


@app.get("/chat")
async def chat_page(request: Request):
    """Chat with Sheet page."""
    return templates.TemplateResponse("chat.html", {"request": request})


@app.get("/logs")
async def logs_page(request: Request):
    """Logs viewer page."""
    return templates.TemplateResponse("logs.html", {"request": request})
