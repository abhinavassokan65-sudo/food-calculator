# HealthLens — Standalone Website & Backend

A standalone full-stack nutrition & daily progress web application with a dedicated **HTML/CSS/JS frontend** (`frontend/`) and a **Starlette + SQLite Python backend** (`backend/`).

## Architecture

- **Frontend (`frontend/`)**:
  - `index.html`, `styles.css`, `app.js` — responsive web app with accessible tab navigation (`Scan & Log Meal`, `Today's Progress & Check-in`, `Progress History & Trends`), native `<dialog>` modals, phone camera capture, drag-and-drop image upload, interactive SVG donut & history charts, and responsive stacked tables.
- **Backend (`backend/`)**:
  - `server.py` — Starlette REST API (`/api/profile`, `/api/analyze`, `/api/meals`, `/api/checkins`, `/api/history`, `/api/backup`) + static file hosting.
  - `database.py` — SQLite persistence (`data/healthlens.db`) for user profiles, meal logs, and daily wellness check-ins.
  - `nutrition.py` — BMI, Mifflin-St Jeor daily targets, Pillow image normalization, and built-in sample meals.
  - `gemini_vision.py` — Server-side Gemini Vision integration (`gemini-4-hydrogen` via `google-genai`).

## Run Locally

```bash
cd /Users/abhinavashokan/.gemini/antigravity/scratch/healthlens-web
export GEMINI_API_KEY="your-google-ai-studio-key"   # optional; or add via API Key Setup in the UI
./run_server.sh
```

Then open **http://localhost:8000** in your browser.

## Host 24/7 Locally on macOS (`launchd`)

To keep the standalone website running automatically in the background across reboots and crashes:

1. Create `~/Library/LaunchAgents/com.healthlens.web.plist`:
   ```xml
   <?xml version="1.0" encoding="UTF-8"?>
   <!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
   <plist version="1.0">
   <dict>
     <key>Label</key>
     <string>com.healthlens.web</string>
     <key>ProgramArguments</key>
     <array>
       <string>/Users/abhinavashokan/.gemini/antigravity/scratch/healthlens-web/run_server.sh</string>
     </array>
     <key>EnvironmentVariables</key>
     <dict>
       <key>GEMINI_API_KEY</key>
       <string>your-google-ai-studio-key</string>
     </dict>
     <key>RunAtLoad</key>
     <true/>
     <key>KeepAlive</key>
     <true/>
     <key>StandardOutPath</key>
     <string>/tmp/healthlens-web.out.log</string>
     <key>StandardErrorPath</key>
     <string>/tmp/healthlens-web.err.log</string>
   </dict>
   </plist>
   ```
2. Load and start the background service:
   ```bash
   launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.healthlens.web.plist
   ```
3. Prevent Mac sleep (so it stays reachable 24/7 in **System Settings → Energy / Battery**, or keep AC power awake).
4. Access from your phone on the same Wi-Fi at `http://<your-mac-ip>:8000` (find your IP with `ipconfig getifaddr en0`), or use **Tailscale** / **Cloudflare Tunnel** to reach it securely outside your home network.

## Hosting on Streamlit vs. Standalone Web

- **Streamlit Community Cloud** only serves `streamlit run app.py` and does not expose a separate Starlette/Uvicorn web server. To host on Streamlit Community Cloud, deploy the Streamlit edition at `../healthlens-streamlit/app.py`.
- To host this standalone HTML/CSS/JS + Starlette website in the cloud 24/7, deploy this folder to any Python ASGI host (such as **Render**, **Railway**, or **Fly.io**) using `uvicorn backend.server:app --host 0.0.0.0 --port $PORT`.
