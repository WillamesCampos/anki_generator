# Frontend

React SPA (Vite) that consumes the Django API (`/api/v1/...`). See the
[PRD](../PRD.md) for product scope and roadmap.

## Running

```bash
make frontend-install   # or: cd frontend && npm install
make frontend-dev       # or: cd frontend && npm run dev
make frontend-test      # or: cd frontend && npm test
```

Opens at `http://localhost:5173`. The Django API must be running
(`make up` from the repository root) at `http://localhost:8000`.

By default the SPA targets `http://localhost:8000/api/v1`. Copy
`.env.example` to `.env.local` and adjust `VITE_API_BASE_URL` and
`VITE_GOOGLE_CLIENT_ID`:

```bash
cp .env.example .env.local
```

## Routes

| Path | Screen |
|---|---|
| `/login` | E-mail/password and Google login |
| `/forgot-password`, `/reset-password` | Password recovery (link sent by e-mail) |
| `/` | Home: last studied deck, daily goal, rating statistics, PDF export |
| `/decks`, `/decks/new`, `/decks/:deckId` | Deck list, creation and detail (edit, soft delete) |
| `/decks/:deckId/cards` | Paginated card management |
| `/decks/:deckId/study` | Study session (FSRS ratings: Again / Hard / Good / Easy) |
| `/categories`, `/reports`, `/ai-chat` | Placeholders for upcoming milestones |

## Authentication

### E-mail and password

`/login` posts to `/auth/login/` (`dj_rest_auth.views.LoginView`) and works
end to end without any Google credentials. Seed some users first:

```bash
make seed   # or: poetry -C django run python manage.py seed_decks --reset
```

Every seeded user (e.g. `seed_ana@seed.local`) uses the password defined by
`SEED_PASSWORD` in `django/.env`.

### Google

`/login` uses Google Identity Services with the OAuth2 "token client" flow,
which returns an `access_token` (the newer "Sign In" button returns an ID
token that is incompatible with the backend's `GoogleOAuth2Adapter`). It needs
`VITE_GOOGLE_CLIENT_ID` (frontend) **and** `GOOGLE_OAUTH_CLIENT_ID` /
`GOOGLE_OAUTH_CLIENT_SECRET` in `django/.env` (backend). Without them the
login screen shows a hint instead of the button.

### Session handling

The SPA stores both the `access` and `refresh` tokens. On a 401 it renews
via `/auth/token/refresh/` and retries the original call once; it only logs
out (`auth:session-expired` event, redirect to `/login`) if the refresh also
fails. Concurrent 401s share a single refresh request. See
`src/api/client.js`.

## Quality and tests

Vitest + React Testing Library + jsdom:

```bash
npm test             # single run
npm run test:watch   # watch mode
npm run lint
npm run build
```

The layout uses a tablet breakpoint at `1024px`: without a manual preference,
the sidebar collapses automatically. A user choice is persisted in
`localStorage` and wins over the breakpoint.

## Design tokens

`src/tokens/` holds `tokens.js` / `tokens.css` (values), `AUDIT.md` (where
each value comes from) and `VISUAL_AUDIT.md` (the consistency checklist run
against the code).
