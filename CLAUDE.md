# CLAUDE.md

Telegram bot for an ultimate frisbee team. It lives in a forum group (topics) and tracks field and gym attendance, birthdays, the pastry list and team stats. Runs as a single process on the team VPS.

## Source of truth

- Behaviour is specified with OpenSpec under `openspec/`. Read the relevant spec in `openspec/specs/` (or the active change in `openspec/changes/`) before changing behaviour.
- Implement changes with `/openspec-apply-change`; plan new ones with `/openspec-propose`.
- The current build plan is `openspec/changes/add-team-bot/` (proposal, design, specs, tasks).

## Stack

- Python 3.12, managed with `uv` (`pyproject.toml` + `uv.lock`).
- `python-telegram-bot` v21+ (async, `JobQueue`), polling mode, no webhook.
- SQLAlchemy 2 async + `aiosqlite`, migrations with Alembic. SQLite file in `data/bot.db`.
- `pydantic-settings` for config, `httpx` for Open-Meteo.
- Deploy: Docker Compose on the VPS.

## Commands

```bash
uv sync                                  # install
uv run python -m ultimate_bot            # run bot locally (needs .env)
uv run alembic upgrade head              # apply migrations
uv run alembic revision --autogenerate -m "msg"   # new migration
uv run pytest                            # tests
uv run ruff check --fix && uv run ruff format     # lint + format
uv run mypy src                          # type check (strict)
docker compose up -d --build             # deploy on VPS
docker compose logs -f bot               # follow logs
```

## Architecture rules

- One package `src/ultimate_bot/`. Each feature lives in `features/<name>/` with:
  - `handlers.py`: Telegram adapter only (parse update, call service, reply, keyboards).
  - `service.py`: domain logic + DB access; takes an `AsyncSession`, never imports `telegram`.
  - `register(app: Application) -> None` wires handlers and jobs.
- Shared helpers go in `core/` (auth, chat guard, time utils, mentions). Do not duplicate them in features.
- The DB is the single source of truth for attendance. Telegram polls and messages are only UI.
- Persist anything needed after a restart (e.g. `poll_id` to session mapping) in the DB, not in `bot_data`/`chat_data`.
- Schema changes always ship with an Alembic migration. Never edit an applied migration.

## Domain rules (easy to get wrong)

- All dates/times are `Europe/Rome` (`zoneinfo`). Use `core/timeutil.py`, never naive `datetime.now()`.
- Coach/captain = admin of the configured group (`getChatAdministrators`, cached 5 min). Admin actions run in private chat and re-check admin on every callback.
- The bot only acts in `GROUP_CHAT_ID` and private chats; ignore every other chat.
- Field poll: native, non-anonymous, options Presente/Assente, opens 16:00 the day before, ping 13:00, closes 15:00 on the day. Carpool message stays at 07:00 on the day. Admin corrections beat poll answers. Non-voters count as absent.
- Missed votes: non-staff players without an answer when the field poll closes get a strike (`players.missed_votes`); at `MISSED_VOTES_LIMIT` they go on the pastry list (reason "sondaggio") and the counter resets. An admin adding an unanswered player after the close adds them to the equipment duty as `extra` (kept by `/responsabili`).
- Gym: one check-in per player per Rome day from a non-forwarded photo in the gym topic. Weekly target 2, capped at 100% per ISO week. Leaderboard uses absolute counts.
- Monthly winners: max absolute count, ties all win, nobody if max is 0.

## Python and Telegram conventions

- Full type hints, `mypy --strict` clean. `ruff` for lint and format.
- Async everywhere: no blocking I/O in handlers (no `requests`, no sync DB calls).
- Messages use `ParseMode.HTML`; escape every user-provided string with `html.escape`. Mentions via `core/mention.py`.
- User-facing text is Italian; code, identifiers, comments, commits are English.
- Keep `callback_data` under 64 bytes (compact prefixes like `fa:<session_id>:<player_id>`).
- Fixed schedule times are constants in `config.py`, not env vars.
- Use `logging`, never `print`. Never log the bot token or `.env` content.
- Secrets only in `.env` (git-ignored). `.env.example` documents the keys.

## Testing

- Unit-test services with in-memory SQLite (`sqlite+aiosqlite:///:memory:`) and `pytest-asyncio`.
- Stub external HTTP with `httpx.MockTransport`; never call Telegram or Open-Meteo in tests.
- Time-dependent logic takes `now`/`today` as a parameter so tests can fix the clock.
- Manual checks run against a separate Telegram test group, never the real team group.

## Telegram setup (manual, once)

1. BotFather: create bot, `/setprivacy` -> Disable (needed to see gym photos).
2. Add the bot to the forum group as admin (manage messages, pin messages, invite users, reactions).
3. In each topic run `/imposta_topic campo|palestra|generale`.
