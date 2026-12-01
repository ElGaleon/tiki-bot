# Tasks

## 1. Data

- [x] 1.1 Add nullable `end_time` to `RecurringTraining` and `TrainingSession` and write the Alembic migration with native `op.add_column` / `op.drop_column` (no batch); verify on a copy of `data/bot.db` that `upgrade head` and `downgrade -1` keep the row counts of `field_attendance`, `carpool_offers` and `carpool_rides`

## 2. Parsing and formatting

- [x] 2.1 Add `parse_time_range` and `fmt_time_range` to `core/timeutil.py`; verify tests: `20:00-22:00`, `8:30-10:00`, `20:00` (no end), `22:00-20:00`, `20:00-20:00`, `20:00-25:00`, and `fmt_time_range` with and without end
- [x] 2.2 Change `parse_slot`, `parse_dated_slot`, `parse_time_place` to require the range and return the end, with error messages showing the new example format; update the slot prompts in `schedule/handlers.py`; verify tests in `tests/test_schedule_weather.py` for each format, missing end and end before start

## 3. Service

- [x] 3.1 Add `end` keyword to `add_recurring`, `update_recurring`, `add_extra`, `edit_session`; copy it in `materialize`, propagate it in `update_recurring`, add `end_time` to `Planned` and `trainings_on`; pass it from the handlers; verify tests: materialized sessions carry the recurrence end, a recurrence edit updates unmodified pending sessions but not modified ones, `edit_session` sets it, lookup shows it for stored and projected trainings

## 4. Display

- [ ] 4.1 Use `fmt_time_range` in the poll question and info message (`field_attendance/jobs.py`), `_session_label`, `schedule/handlers.py::_label`, the recurring list, `format_lookup` and the carpool header; verify tests on poll question, `format_lookup` and carpool `render` with and without end, and a manual check in the test group

## 5. Checks

- [x] 5.1 Run `uv run pytest`, `uv run ruff check`, `uv run ruff format --check`, `uv run mypy src`; verify all pass
