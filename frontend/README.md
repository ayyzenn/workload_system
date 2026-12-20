# frontend/

React + Vite (TypeScript) SPA for FWMS.

## Layout

```text
src/
├── components/     # Shared UI (ErrorState, LoadingSpinner, ThemeSwitch)
├── layouts/        # App shell (AppLayout, Header, Sidebar)
├── pages/          # Route screens
├── hooks/
├── services/       # Axios client + API resource modules
├── context/        # Theme + AppProviders
├── routes/         # React Router + nav
├── styles/
├── App.tsx
└── main.tsx
```

## Run

```bash
cd frontend
npm install
npm run dev
```

Open http://127.0.0.1:8085 (local Vite). Docker Compose serves the UI on **8086**.

Backend must be running:

```bash
source ../venv/bin/activate
cd ../backend
uvicorn app.main:app --reload --port 8000
```

## API layer

| Path | Role |
|------|------|
| `src/services/client.ts` | Axios instance + base URL |
| `src/services/errors.ts` | `ApiError` mapping from FastAPI errors |
| `src/services/resources/*` | Centralized endpoint modules |
| `src/components/LoadingSpinner.tsx` | Shared loading UI |
| `src/components/ErrorState.tsx` | Shared error UI + retry |

Env: `VITE_API_BASE_URL` (see `.env.example`).

Named preference-draft dialogs exist under `src/pages/preferences/` but are not
wired into PreferencesPage. Backend draft APIs remain live; JSON import/export
is the supported UI.
