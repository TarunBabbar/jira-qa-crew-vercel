# Jira QA Crew — Vercel

A minimal Flask app that runs the four-agent CrewAI QA pipeline (Jira →
requirements analysis, test plan, test cases, Playwright automation,
traceability) inside a **Vercel Python function**. It reuses the pure Python
`src/jira_qa_crew` package unchanged — no Streamlit, no UI framework.

```
api/index.py            Flask entry point (Vercel Python function)
src/jira_qa_crew/       The pipeline package (pure Python, streamlit-free)
public/index.html       Single-page UI (served by the Vercel CDN)
pyproject.toml          tool.vercel.entrypoint = api.index:app
requirements.txt        Python deps (no streamlit/pandas)
vercel.json             Function config: maxDuration 300s, 2GB memory
```

## How it works

- `POST /api/run` with `{"tickets": ["MDP-7"]}` runs the real pipeline
  synchronously (fetch → analysis → plan → cases → playwright) and returns the
  full structured result as JSON, every rendered artifact (markdown/CSV), and a
  base64 ZIP of the artifacts.
- `GET /` serves `public/index.html` from the CDN; `GET /health` is liveness.
- The pipeline is capped at **1 ticket per request** — one ticket is four
  sequential LLM calls, roughly 3–6 minutes, which fits Vercel's 300s Hobby
  max duration. On Pro you can raise `maxDuration` in `vercel.json` (up to
  800s, or 1800s in the extended-duration beta) and bump
  `MAX_TICKETS_PER_REQUEST` in `api/index.py`.

## Deploy to Vercel

1. Push this repo to GitHub.
2. Vercel → **New Project** → import the repo.
3. **Root Directory**: leave as `/` (the whole repo is the app). Framework
   auto-detects **Flask** via `pyproject.toml`.
4. Project Settings → Environment Variables (required for a live run):

   ```
   LLM_MODEL=deepseek/deepseek-v4-flash
   LLM_API_KEY=<your Command Code API key>
   LLM_BASE_URL=https://api.commandcode.ai/provider/v1
   LLM_TEMPERATURE=0.1
   LLM_MAX_TOKENS=16000
   LLM_STRUCTURED_OUTPUT=auto

   JIRA_INTEGRATION_MODE=rest
   JIRA_URL=https://your-domain.atlassian.net
   JIRA_EMAIL=you@example.com
   JIRA_API_TOKEN=<your Jira API token>

   OUTPUT_DIR=/tmp/qa-outputs
   JIRA_QA_CREW_SKIP_DOTENV=1
   ```

   Nothing secret lives in the repo; all secrets come from Vercel env vars.

5. **Deploy**. Open the URL, enter a ticket ID (default `MDP-7`), and run.

## Local testing

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate   |  macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
flask --app api/index run --port 5000     # http://localhost:5000
```

To test against local fixtures without Jira (still calls the LLM, costs tokens):

```bash
set DEMO_MODE=true
flask --app api/index run --port 5000
# POST /api/run  {"tickets": ["VWO-48"]}
```

## Limitations

- **Ephemeral storage**: artifacts are returned in the response (and as a ZIP),
  not persisted. `OUTPUT_DIR` points at `/tmp` on Vercel.
- **One ticket per request** on Hobby (300s function limit). Longer/multi-ticket
  runs need Pro or an async design.
- **Live Jira** requires the Jira REST env vars above; without them the run
  returns a clear 400 listing what's missing.
