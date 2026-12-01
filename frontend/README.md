# NIRMAAN frontend

The React workspace runs in `frontend/`. Use Node 24 and the backend environment described in the root README.

## Run locally

From `backend/`, activate the Python environment and run `python -m uvicorn app.main:app --port 8000`. From `frontend/`, run:

```sh
npm ci
npm run dev
```

Open the local URL printed by Vite. Its development proxy forwards `/api` to port 8000. Set `NIRMAAN_API_PROXY` to use another backend during development. A production host should serve `dist/`, rewrite client-side routes to `index.html`, and forward `/api/v1` to FastAPI. Alternatively, provide the full API prefix in `VITE_API_URL` at build time and configure backend CORS.

## Project data

Project creation, listing, metadata updates, and deletion use the Prompt 01 API. Text and PDF submissions use the contracted input endpoints. Prompt 01 returns HTTP 501 for ingestion and generation. Input errors preserve the text, configuration, and selected file during the session. After a page reload the browser requires reselecting the file.

The example library contains three editable, explicitly labelled projects. Their graph, review edits, positions, and approval state persist in browser local storage. JSON, Markdown, and ZIP downloads include the current local project snapshot. The example after a failed upload is independent of the uploaded document.

## Verify

```sh
npm run typecheck
npm test
npm run build
npx playwright test
```

The browser suite starts Vite and FastAPI on ports 8173 and 8174 and uses a disposable SQLite database in the OS temporary directory. It expects the backend virtual environment under `backend/.venv` and an installed Chrome browser. Set `NIRMAAN_BROWSER=msedge` to use Edge. It exercises the real PDF endpoint and continues review, editing, and export on the labelled example at desktop and mobile sizes.
