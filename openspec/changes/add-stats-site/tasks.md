# Tasks

## 1. Queries (stats-site)

- [x] 1.1 In `stats/service.py`: shared "held session" filter used by `compute`, `field_presence_dates`, `player_history`, `attendance_sheet`, `gym_slots`, `weekly_totals`, `group_field`, `group_gym`; `iso_weeks` in `core/timeutil.py`; verify unit tests

## 2. Bot command

- [x] 2.1 `STATS_TOKEN` and `STATS_BASE_URL` settings; `/sito` in `stats/handlers.py`, command menus and help; verify scenario tests for "Link al sito"

## 3. Dashboard (Streamlit)

- [x] 3.1 `dashboard/data.py`: pure DataFrame builders (field and gym register with team row, leaderboard sorting, weekly series, period shortcuts, month navigation); verify scenario tests on the world DB for every register, summary, filter and history scenario
- [x] 3.2 `dashboard/app.py` + `views.py`: `st.navigation` with the four pages; verify an `AppTest` run of each page renders without exceptions
- [x] 3.3 `dashboard/__main__.py` launcher: token check, `baseUrlPath = s/<token>` via env, hardened client config; verify a test that starts the server and gets 404 outside `/s/<token>/` and 200 inside

## 4. Deploy

- [x] 4.1 Remove the Starlette `web/` package; `web` service in `docker-compose.yml` on `127.0.0.1:8090`, `.env.example`, README with reverse proxy (WebSocket, headers, no access log); verify `docker compose config`

## 5. Checks

- [x] 5.1 Run `uv run pytest`, `uv run ruff check`, `uv run ruff format --check`, `uv run mypy src`

## 6. Layout del vecchio sito

- [x] 6.1 `stats/service.py`: `held_sessions` and `field_answers`; remove `attendance_sheet`, `player_history`, `field_presence_dates`, `weekly_totals`, `gym_slots`, `group_field`, `group_gym`
- [x] 6.2 `dashboard/data.py`: events frame (`event_rows`, `load_events`) and pure tables for Statistiche, Anno and Giocatore; verify scenario tests for "Eventi contati", "Statistiche di squadra", "Presenze della stagione", "Scheda del giocatore"
- [x] 6.3 `dashboard/views.py` + `app.py`: one script with sidebar page radio and filters; remove month registers and weekly charts; verify an `AppTest` run of each page
- [x] 6.4 Run `uv run pytest`, `uv run ruff check`, `uv run ruff format --check`, `uv run mypy src`
