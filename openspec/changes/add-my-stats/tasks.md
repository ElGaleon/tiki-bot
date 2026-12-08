# Tasks

## 1. Service

- [x] 1.1 Move `season_period` and `MAX_PERIOD_DAYS` from `dashboard/data.py` to `schedule/service.py`; update dashboard callers and tests
- [x] 1.2 `stats/service.py`: `player_stats` (row of one player from `compute`) and `format_player_report`; unit test with in-memory SQLite

## 2. Bot command

- [x] 2.1 `/mie_stats` in `stats/handlers.py` (registered check, staff message, out-of-season), wired in `register`; add to `PUBLIC_COMMANDS` in `app.py`
- [x] 2.2 Verify `uv run pytest`, `uv run mypy src`, `uv run ruff check`
