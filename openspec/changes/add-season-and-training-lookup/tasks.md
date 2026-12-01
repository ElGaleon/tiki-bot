# Tasks

## 1. Season (field-training-schedule)

- [x] 1.1 Add `Season` model (`seasons`: `id`, `start_date`, `end_date`) to `db/models.py` and generate the Alembic migration; verify `uv run alembic upgrade head` and `uv run alembic downgrade -1` on a copy of `data/bot.db` keep all other tables' rows
- [x] 1.2 Implement `get_season`, `in_season`, `set_season` (validation, cleanup of out-of-season recurring sessions without poll from today on, re-materialize) and the season check in `materialize`; verify tests: no season = unchanged behaviour, end before start rejected, sessions after a new end removed, session with poll kept, past sessions kept, materialization starts at season start, extra outside season still created
- [ ] 1.3 Add admin `/stagione` in private (no args shows season or "non impostata", two `GG/MM/AAAA` dates set it); verify non-admin refused and group usage redirected, manually in the test group

## 2. Training lookup (training-lookup)

- [x] 2.1 Implement `parse_lookup_day` and `trainings_on` (DB sessions incl. cancelled, plus recurrences projected for future in-season days without a session row, sorted by time); verify tests for `oggi`, `domani`, `02/12/26`, `02/12/2026`, `31/02/2027`, `sabato`, a cancelled session, a day beyond the 14-day horizon, a day after season end, a modified session winning over its recurrence
- [ ] 2.2 Add `/allenamento` handler (usage text with the four forms on any invalid input, HTML-escaped place, Google Maps link when coordinates exist, "Nessun allenamento" with date) and register it in `app.COMMANDS`; verify a unit test on the message formatter and a manual check in group and private chat

## 3. Google Maps link (field-training-schedule)

- [x] 3.1 Implement `coords_from_maps_url` (patterns `!3d!4d`, `q`/`query`/`ll`/`center`/`destination`, `@lat,lon`, path `lat,lon`, range check, URL-decoded so consent redirects work); verify parametrized tests with one URL per pattern, a consent URL, a URL without coordinates and out-of-range values
- [x] 3.2 Implement `resolve_maps_link` (https and Google host allowlist, short links resolved with `http.stream` + `follow_redirects`, 5 s timeout, httpx default redirect limit, Italian `ScheduleError` on failure); verify tests with `httpx.MockTransport` for a short-link redirect, a timeout, and a non-Google host rejected without any request
- [ ] 3.3 Use it in `place_given` for text starting with `http` and update `PLACE_PROMPT`; verify manually: long link, short link, bad link in `/allenamento_extra`

## 4. Checks

- [x] 4.1 Run `uv run pytest`, `uv run ruff check`, `uv run ruff format --check`, `uv run mypy src`; verify all pass
