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

The UI is built into an nginx image and served by the Docker stack at
http://localhost:8086 (see `miscellaneous/docs/DEVELOPMENT.md`). nginx serves
the build and proxies `/api` to the backend, so the bundle never contains a
backend address.

For hot reload while the dev stack runs:

```bash
cd frontend
npm ci
npm run dev    # http://localhost:8085, /api proxied to localhost:8001
```

## API layer

| Path | Role |
|------|------|
| `src/services/client.ts` | Axios instance + base URL |
| `src/services/errors.ts` | `ApiError` mapping from FastAPI errors |
| `src/services/resources/*` | Centralized endpoint modules |
| `src/components/LoadingSpinner.tsx` | Shared loading UI |
| `src/components/ErrorState.tsx` | Shared error UI + retry |

Env: `VITE_API_BASE_URL`. Leave it empty (the default) for same-origin `/api`.

Named preference-draft dialogs exist under `src/pages/preferences/` but are not
wired into PreferencesPage. Backend draft APIs remain live; JSON import/export
is the supported UI.
