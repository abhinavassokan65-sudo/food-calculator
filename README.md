# Food Calculator (HealthLens)

Full-stack nutrition scanner & daily progress tracker with both a standalone website (`web/`) and a Streamlit app (`streamlit/`), backed by SQLite and Gemini Vision (`gemini-4-hydrogen`).

## Included Versions

- **`web/`** — Standalone HTML/CSS/JS website (`web/frontend/`) + Starlette/Uvicorn REST API (`web/backend/`).
- **`streamlit/`** — Streamlit app (`streamlit/app.py`) ready for Streamlit Community Cloud.

## Quick Start

### Standalone Website
```bash
cd web
pip install -r requirements.txt
./run_server.sh
```
Open `http://localhost:8000`.

### Streamlit App
```bash
cd streamlit
pip install -r requirements.txt
streamlit run app.py
```
