# Tasks

## 1. Scaffolding

- [x] 1.1 Create `pyproject.toml` (uv, Python 3.12, deps: `python-telegram-bot[job-queue]`, `sqlalchemy[asyncio]`, `aiosqlite`, `alembic`, `pydantic-settings`, `httpx`; dev: `pytest`, `pytest-asyncio`, `ruff`, `mypy`) with ruff/mypy/pytest config; verify `uv sync` succeeds
- [x] 1.2 Create package layout `src/ultimate_bot/` (`config.py`, `app.py`, `__main__.py`, `db/`, `core/`, `features/<name>/`) per design.md; verify `uv run python -c "import ultimate_bot"` succeeds
- [x] 1.3 Add `.env.example` (`BOT_TOKEN`, `GROUP_CHAT_ID`, `DATABASE_URL`, `LOG_LEVEL`), `.gitignore` (`.env`, `data/`, `.venv/`); verify `.env` is ignored by `git check-ignore .env`

## 2. Core: config, DB, app

- [x] 2.1 Implement `config.py` Settings (pydantic-settings) and schedule time constants; verify a test fails fast on missing `BOT_TOKEN`
- [x] 2.2 Implement `db/base.py` and `db/models.py` with all tables and constraints from design.md; verify a test creates the schema on in-memory SQLite
- [x] 2.3 Init Alembic with async env and the initial migration; verify `uv run alembic upgrade head` creates `data/bot.db` with all tables
- [x] 2.4 Implement `core/timeutil.py` (now in Europe/Rome, ISO week bounds, Thursday rule, 29/02 rule); verify unit tests for week edges and leap years pass
- [x] 2.5 Implement `core/chat_guard.py` and `core/mention.py` (HTML-escaped `tg://user?id=` mention); verify unit test escapes `<b>` in names
- [ ] 2.6 Implement `app.py` (`Defaults(tzinfo, parse_mode=HTML)`, sessionmaker in `bot_data`, global error handler, feature `register()` loop, startup admin-status check) and `__main__.py` running `run_polling(allowed_updates=Update.ALL_TYPES)`; verify the bot starts against a test token and answers `/start` in private

## 3. Roles and topics (group-topics, team-roster roles)

- [x] 3.1 Implement `core/auth.py` `is_admin` with 5-minute TTL cache over `getChatAdministrators`; verify unit test with fake bot covers cache hit and expiry
- [ ] 3.2 Implement `features/topics` (`/imposta_topic <ruolo>` admin-only, stored `thread_id`, `get_thread_id(key)` returning None + warning when missing); verify service tests for replace and invalid role, and manual test in the test group

## 4. Roster (team-roster)

- [x] 4.1 Implement roster service: register/update player, get-or-create unregistered player from Telegram user, validation (names 1-50, GG/MM/AAAA, age 5-100); verify unit tests for each validation rule and that re-registration keeps history
- [ ] 4.2 Implement `/registrami` ConversationHandler in private and deep-link reply in group; verify manual flow in private chat and group reply
- [ ] 4.3 Implement admin `/giocatori` private flow to edit player data with inline keyboard; verify non-admin is refused and an admin edit persists

## 5. Field schedule (field-training-schedule)

- [x] 5.1 Implement schedule service: recurring CRUD, idempotent materialization of next 14 days, single-session edit (`modified`), extra session, cancel; verify unit tests: materialization twice yields no duplicates, recurring edit skips modified sessions, cancelled excluded
- [ ] 5.2 Implement admin private commands `/ricorrenti`, `/allenamento_extra`, `/modifica_allenamento`, `/annulla_allenamento` and 00:05 materialization job; verify manual creation of a recurring training shows upcoming sessions

## 6. Weather

- [x] 6.1 Implement Open-Meteo client (hourly forecast at session time, weathercode to emoji, 5 s timeout, returns None on failure); verify unit tests with `httpx.MockTransport` for success and timeout

## 7. Field attendance (field-attendance)

- [x] 7.1 Implement attendance service: upsert from poll answer, retract deletes, admin override wins over poll, ignore answers after close, non-voters list; verify unit tests for each rule
- [ ] 7.2 Implement 07:00 job (info message with weather + pastry list, native non-anonymous poll, persist `poll_id`/`poll_message_id`), `PollAnswerHandler`, 13:00 ping job, 15:00 `stopPoll` job; verify on the test group by temporarily triggering jobs with `job_queue.run_once`
- [ ] 7.3 Implement startup catch-up (send missing poll in window, close stale poll) and immediate poll for same-day extra session and cancel flow (stop poll + notice); verify by restarting the container inside and after the window
- [ ] 7.4 Implement admin `/presenze` private flow (session, players, toggle with compact `callback_data`, admin re-check per callback); verify a correction after close is reflected in `/classifica`

## 8. Gym (gym-attendance)

- [x] 8.1 Implement gym service: check-in once per Rome day, admin add/remove, weekly percentage with cap 2, Thursday rule, completed weeks only, from registration week; verify unit tests including the 3+1 = 75% scenario and "n/d"
- [ ] 8.2 Implement photo handler filtered on gym thread (skip forwarded and bot messages) with 🔥 reaction on first daily check-in, and admin `/palestra_correggi`; verify manual test: two photos same day count 1

## 9. Stats (attendance-stats)

- [x] 9.1 Implement stats service: field count and %, gym absolute and %, per range; monthly winners with ties and zero rule; verify unit tests for cancelled-session %, ties, empty month
- [ ] 9.2 Implement `/classifica`, `/stats GG/MM/AAAA GG/MM/AAAA` (usage on invalid/inverted range) and monthly summary job (day 1, 09:00, topic generale); verify output on test group and by triggering the job once

## 10. Birthdays and pastry (birthdays, pastry-duty)

- [x] 10.1 Implement pastry service and commands `/paste`, admin `/paste_aggiungi`, `/paste_fatto`; verify unit tests for add, settle, open list
- [ ] 10.2 Implement 09:00 birthday job (mentions, 29/02 rule, adds pastry entry); verify unit test for birthday selection on 28/02 non-leap and manual trigger on test group

## 11. Deploy and docs

- [ ] 11.1 Add `Dockerfile` (uv, non-root user) and `docker-compose.yml` (`restart: unless-stopped`, `env_file: .env`, volume `./data:/app/data`, entrypoint `alembic upgrade head` then bot); verify `docker compose up -d --build` runs and `docker compose logs` shows polling started
- [ ] 11.2 Write `README.md` (BotFather privacy off, bot admin, `.env`, `/imposta_topic`, `/ricorrenti`, backup/rollback); verify the steps by following them on the VPS

## 12. Integration

- [x] 12.1 Run `uv run ruff check`, `uv run ruff format --check`, `uv run mypy src`, `uv run pytest`; verify all pass
- [ ] 12.2 End-to-end on the VPS test group: register 2 users, run a field day (07:00 poll, 13:00 ping, 15:00 close, admin correction), post gym photos, check `/classifica`, trigger birthday and monthly summary; verify every spec scenario observed

## Workflow follow-up

- Archive the change with `/openspec-archive-change` after the VPS test passes.
- Evaluate a read-only Streamlit dashboard as a separate change.
