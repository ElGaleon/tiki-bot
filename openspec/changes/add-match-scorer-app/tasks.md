# Tasks

## 1. Setup

- [ ] 1.1 Declare `starlette` and `uvicorn` (pinned to the installed minor) as direct dependencies, add `SCORER_PORT` to `config.py` and `WEBAPP_BASE_URL` to `Settings` and `.env.example`; verify `uv sync` and `uv run mypy src`
- [ ] 1.2 Add `matches.client_id` (unique, nullable) with an Alembic migration; verify `upgrade head` and `downgrade -1`

## 2. Match editing service

- [ ] 2.1 `features/matches/service.py`: `create_match` (idempotent on `client_id`), `update_match`, `put_point` (replace, no gaps), `delete_point` (renumber), `insert_point` (shift); unit tests cover "Risposta persa", "Eliminazione di un punto", "Correzione da video", "Data stimata corretta", "Chiusura"

## 3. HTTP server and auth

- [ ] 3.1 `features/scoring/auth.py::verify_init_data`; unit tests with init data signed in the test cover valid, tampered ("Firma alterata"), expired (>24 h) and missing hash
- [ ] 3.2 `features/scoring/api.py` Starlette routes from the design, boundary validation, 401/403/422 responses; tests with Starlette `TestClient` (or `httpx.ASGITransport`) and a stub `AdminCache` cover auth, "Admin rimosso", validation errors and every route
- [ ] 3.3 Start/stop the server in `app.py` `_post_init`/`_post_shutdown` with the signal-free `uvicorn.Server` subclass; skip when `WEBAPP_BASE_URL` is unset; test that shutdown stops the server task
- [ ] 3.4 `/partita` in `features/scoring/handlers.py` (private, admin only, web_app button, message when not configured) wired in `register` and the admin command menu; scenario tests cover "Admin in privato" and "Non admin"

## 4. Mini App

- [ ] 4.1 `features/scoring/static/index.html`: match list and creation, settings screen; verify in the browser preview against a local server with auth bypassed only in a test fixture (never in code paths that ship) that "Nuova partita di torneo" and "Riprendere una partita" work
- [ ] 4.2 Point screen: line toggle, player grid, codes per player, puller and hang time, previous/next point, line carried over; verify "Linea ripresa dal punto precedente" and "Punto con meta e difesa" in the preview
- [ ] 4.3 Offline queue in `localStorage` with pending counter, ordered retry, `client_id` rewrite; verify "Rete assente a bordo campo" and "Chiusura della Mini App con punti in attesa" in the preview with the network throttled to offline

## 5. Deploy and docs

- [ ] 5.1 `docker-compose.yml` publishes `127.0.0.1:8091`; README documents `WEBAPP_BASE_URL`, proxy rules for `/app/` and `/api/` (Caddy and Nginx), opening the app before the match, one scorer per match; verify `docker compose config`
- [ ] 5.2 End-to-end check in the Telegram test group: `/partita`, create a match, save points offline and online, see them in `/mie_stats` and on the "Partite" page; verify `uv run pytest`, `uv run mypy src`, `uv run ruff check`
