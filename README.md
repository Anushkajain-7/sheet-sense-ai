# SheetPulse AI 🚀

**LLM-powered Google Sheet Assistant & Analytics Dashboard**

A full-stack Python web app that connects to Google Sheets, computes analytics with pandas, generates chart visualisations, and provides AI-powered insights using an open-source LLM (Ollama).

---

## Features

| Feature | Description |
|---------|-------------|
| 📊 **Connect** | Link any Google Sheet via Spreadsheet ID |
| 📈 **Dashboard** | KPI cards, auto-generated charts, data cleaning tools |
| 🤖 **AI Insights** | LLM-powered summaries (Ollama) with rule-based fallback |
| 💬 **Chat** | Ask natural-language questions about your data |
| 📝 **Logs** | Every query logged to a Sheets "Logs" tab |
| 🛡️ **Non-hallucination** | LLM only explains computed stats — never invents numbers |

---

## Quick Start

### 1. Clone & Install

```bash
cd sheet-sense-ai
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
```

### 2. Google Sheets Setup

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create a project → Enable **Google Sheets API** + **Google Drive API**
3. Create a **Service Account** → Download the JSON key
4. Save it as `credentials/service_account.json`
5. **Share your Google Sheet** with the service account email (e.g., `sheetpulse@project.iam.gserviceaccount.com`)

### 3. Configure `.env`

```env
GOOGLE_APPLICATION_CREDENTIALS=credentials/service_account.json
SPREADSHEET_ID=your_spreadsheet_id_here
DATA_TAB=Data
LOGS_TAB=Logs
LLM_PROVIDER=ollama       # or "none" for fallback mode
OLLAMA_MODEL=llama3:8b
OLLAMA_URL=http://localhost:11434
```

### 4. (Optional) Install Ollama

```bash
# macOS
brew install ollama
ollama pull llama3:8b
ollama serve    # runs on port 11434
```

Set `LLM_PROVIDER=none` in `.env` to skip LLM and use the rule-based fallback.

### 5. Run the App

```bash
python -m uvicorn app.main:app --reload --port 8000
```

Open **http://localhost:8000** in your browser.

---

## Sample Google Sheet Format

### Data Tab

| Name | Category | Sales | Region | Date | Rating |
|------|----------|-------|--------|------|--------|
| Alice | Electronics | 1200 | North | 2024-01-15 | 4.5 |
| Bob | Clothing | 350 | South | 2024-01-16 | 3.8 |

### Logs Tab (auto-created)

| timestamp | question | answer_summary | sheet_name | processing_time_ms | source |
|-----------|----------|----------------|------------|-------------------|--------|

---

## Project Structure

```
sheet-sense-ai/
├── app/
│   ├── main.py                 # FastAPI app + page routes
│   ├── routers/
│   │   ├── sheets.py           # /api/connect, /api/preview
│   │   ├── analytics.py        # /api/stats, /api/charts, /api/clean
│   │   ├── chat.py             # /api/chat, /api/insights
│   │   └── logs.py             # /api/logs
│   ├── services/
│   │   ├── sheets_client.py    # Google Sheets read/write + CSV fallback
│   │   ├── analytics.py        # Pandas EDA, cleaning, outlier detection
│   │   ├── llm_client.py       # Ollama LLM integration + fallback
│   │   └── chat_engine.py      # NL question → analytics router
│   ├── templates/              # Jinja2 HTML (dark theme)
│   └── static/
│       ├── css/style.css
│       ├── js/app.js
│       └── charts/             # Generated chart PNGs
├── credentials/                # (gitignored)
├── data/sample.csv             # Fallback demo dataset
├── .env / .env.example
├── .gitignore
├── requirements.txt
└── README.md
```

---

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/connect` | Connect to a Google Sheet |
| GET | `/api/preview` | Preview first N rows |
| GET | `/api/stats` | Computed statistics |
| GET | `/api/charts` | Generate all charts |
| GET | `/api/charts/{type}` | Generate specific chart |
| POST | `/api/clean` | Clean the data |
| POST | `/api/chat` | Ask a question |
| POST | `/api/insights` | Generate AI insights |
| GET | `/api/logs` | Fetch recent logs |

---

## Tech Stack

- **Backend:** Python 3.10+, FastAPI, Uvicorn
- **Data:** pandas, matplotlib
- **Sheets:** gspread, google-auth
- **LLM:** Ollama (llama3:8b) — local, open-source
- **Frontend:** Jinja2, Bootstrap 5, vanilla JS

---

## License

MIT — built for educational purposes (B.Tech 3rd year project).
