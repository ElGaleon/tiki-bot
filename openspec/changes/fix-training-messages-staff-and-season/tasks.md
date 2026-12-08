# Tasks

## 1. Data

- [x] 1.1 Add `Player.staff` (bool, `server_default="0"`) and an Alembic migration with `op.add_column`; verify `uv run alembic upgrade head` then `downgrade -1` on a copy of the DB

## 2. Uniform training message

- [x] 2.1 Add `core/training_text.py::training_lines` and `weather/service.py::forecast_text`; unit test: lines for place with coords, without coords, forecast failure, cancelled
- [x] 2.2 Use them in the 07:00 info message, the variation notice, `/allenamento` (now with weather) and `/meteo`; delete the old per-handler line building; scenario tests "Stesso formato del sondaggio", "Variazione di orario", "Luogo senza coordinate" pass

## 3. Staff

- [x] 3.1 Registration: `STAFF` state after birthdate with `rs:1`/`rs:0` buttons, text repeats the question, confirmation says staff; scenario tests "Registrazione del coach", "Testo al posto del pulsante"
- [x] 3.2 `/giocatori`: staff toggle button `rt:<player_id>` with admin re-check; scenario test "Admin segna un membro dello staff"
- [x] 3.3 `roster.athletes`; exclude staff in `stats.compute`, `field_presence_dates`, `attendance_sheet` and `non_voters`; tests "Staff con presenze", "Staff torna giocatore", "Coach con più presenze di tutti", "Staff che non ha votato"
- [x] 3.4 `core/admin.require_private_staff`, `field_attendance.service.poll_results`, `/sondaggio` handler and private command menu entry; tests "Coach prima della chiusura", "Membro dello staff non admin", "Giocatore", "Nessun sondaggio aperto"

## 4. Leaderboard denominator

- [x] 4.1 `compute`: `field_held = len(held)` for everyone; drop `since` from `gym.weekly_percentage` / `counted_weeks`; `player_history` over the whole period; tests "Denominatore uguale per tutti", "Correzione su un allenamento prima della registrazione", "Registrazione a metà periodo"

## 5. Season

- [x] 5.1 `core/timeutil.parse_day` (`GG/MM/AAAA` and `GG/MM/AA`), reused by `parse_lookup_day`, `/stagione` and `/stats`; `/stagione` names the invalid date and confirms the counting period; tests "Anno a due cifre" (both), "Data non valida", "Numero di date sbagliato"
- [x] 5.2 `schedule.service.counting_period`; apply it in `/classifica`, `/stats`, the monthly job (skip when `None`) and the site; report shows the clamped dates; tests "Mese di inizio stagione", "Stats a cavallo della fine stagione", "Periodo fuori stagione", "Riepilogo di un mese fuori stagione"

## 6. Checks

- [x] 6.1 Update existing tests whose expectations change (joined_on denominator, one-line `/allenamento`, `/meteo` layout); `uv run pytest`, `uv run ruff check`, `uv run mypy src` pass
- [ ] 6.2 Manual check in the test group: 07:00 message vs `/allenamento oggi`, registration as staff, `/sondaggio` before 15:00, `/classifica` after a correction, `/stagione 01/09/26 30/06/27`
