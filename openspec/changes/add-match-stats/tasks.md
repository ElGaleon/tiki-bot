# Tasks

## 1. Data model

- [x] 1.1 Add `Match`, `MatchPoint`, `PointPlayer`, `PointEvent` to `db/models.py` and `EVENT_WEIGHTS` to `config.py`; generate the Alembic migration and verify `uv run alembic upgrade head` then `downgrade -1` on a copy of `data/bot.db`
- [x] 1.2 Add `openpyxl` to `pyproject.toml` with `uv add openpyxl` and verify `uv sync` and `uv run mypy src` pass

## 2. Stats service

- [x] 2.1 `features/matches/service.py`: `player_game_stats(session, start, end, kinds)` (played, points played, per-code counts, `+`, `-`, `+/-`, averages, mean hang time, staff excluded) and `score(match)`; unit tests with in-memory SQLite cover the spec scenarios "Calcolo per un giocatore", "Filtro per tipo", "Eventi multipli nello stesso punto", "Partita finita", "Partita in corso"

## 3. Import

- [x] 3.1 `features/matches/importer.py::parse_workbook`: sheet kind/date/opponent from the name, training and match layouts, `PULL`/`HANG-TIME (s)` rows by label, finished flag, estimated dates, unknown codes reported; unit tests build small workbooks in memory with `openpyxl` and cover "Tipo dal nome del foglio" and "Data stimata"
- [x] 3.2 `service.replace_imported` with name matching (normalized "Cognome Nome", " (E)" stripped) and replace-by-`source_key` in one transaction; tests cover "Import ripetuto" and "Nome sconosciuto"
- [x] 3.3 `/importa_partite` admin conversation in private (`features/matches/handlers.py`, `register`), reply with counts and warnings; add to admin command menu; scenario test with `tests/scenarios/fake_telegram.py` sends a document and checks the reply
- [x] 3.4 Smoke-check the importer on the real export `Stats - Prima Maschile.xlsx` against a scratch DB (not committed) and verify the per-player `+/-` totals match the `Stats` sheet for a few players

## 4. /mie_stats

- [x] 4.1 Add the "🥏 Gioco" block to `/mie_stats` (`stats/handlers.py`, formatting in service); tests cover "Giocatore con partite" and "Giocatore senza partite"

## 5. Site

- [x] 5.1 `dashboard/data.py`: pure functions for the game leaderboard frame and the match detail grid; unit tests without Streamlit
- [x] 5.2 "Partite" page in `dashboard/views.py` and the page radio in `app.py`; verify locally with `uv run python -m ultimate_bot.dashboard` (filters, sorting, match detail, names escaped)
- [x] 5.3 README: `/importa_partite` usage and the "Partite" page; verify `uv run pytest`, `uv run mypy src`, `uv run ruff check`

## 6. Played matches like the spreadsheet

- [x] 6.1 Add `MatchPlayer` (`match_players`) to this change's migration `fd0b852d0339` (not applied anywhere yet); verify `upgrade head` and `downgrade -1` on a DB copy
- [x] 6.2 Importer reads present players (`PRIORITÀ` = 1 in trainings, A/D set in matches) and `replace_imported` stores them; tests cover "Presenti di un allenamento"
- [x] 6.3 `player_game_stats` counts present players as played; tests cover "Presente senza eventi"; verify on the real export that `+ (Media)` matches the `Stats` sheet for a few players
