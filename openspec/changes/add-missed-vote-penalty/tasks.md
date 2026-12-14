# Tasks

## 1. Schema

- [x] 1.1 Add `Player.missed_votes` and `EquipmentDuty.extra` with defaults; Alembic migration; `MISSED_VOTES_LIMIT = 3` in `config.py`

## 2. Strikes (field-attendance, pastry-duty)

- [x] 2.1 `pastry/service.py`: `MISSED_VOTE_REASON`; `field_attendance/service.py`: `apply_missed_votes` (scheduled sessions only, non-staff registered non-voters, limit -> `pastry.add` + reset); unit tests
- [x] 2.2 `close_poll` calls it in the closing transaction and sends one message in the campo topic (mentions, `n/3`, "lista paste" at the limit; nothing without non-voters); Telegram errors logged; scenario tests incl. cancelled session, staff, admin entry before close, restart

## 3. Extra duty (equipment-duty)

- [x] 3.1 `equipment.add_extra`; `reassign` deletes only `extra = false` rows and `assign` skips existing extras; unit tests
- [x] 3.2 `toggle` handler: after close, a player with no answer toggled present (non-staff) becomes extra and is announced in the campo topic; removing presence keeps the extra; scenario tests

## 4. Checks

- [x] 4.1 Run `uv run pytest`, `uv run ruff check`, `uv run ruff format --check`, `uv run mypy src`
