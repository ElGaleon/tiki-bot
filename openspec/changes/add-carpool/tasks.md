# Tasks

## 1. Topic passaggi (group-topics)

- [x] 1.1 Add `PASSAGGI = "passaggi"` to `ROLES` in `features/topics/service.py` and update the module docstring; verify a test in `tests/test_roster_topics.py` saves the `passaggi` role and the invalid-role reply lists it

## 2. Data model

- [x] 2.1 Add `CarpoolOffer` (unique `session_id`+`driver_id`, CASCADE FKs, `seats`, `departure_place` String(100) not null, `departure_time` Time not null) and `CarpoolRide` (PK `session_id`+`passenger_id`, `offer_id` FK CASCADE) to `db/models.py`, plus `TrainingSession.carpool_message_id`; verify a test creates the schema on in-memory SQLite and a second ride for the same passenger and session raises `IntegrityError`
- [x] 2.2 Generate the Alembic migration (`uv run alembic revision --autogenerate -m "add carpool"`), review it by hand; verify `uv run alembic upgrade head` then `uv run alembic downgrade -1` both succeed on a copy of `data/bot.db`

## 3. Carpool service (field-carpool)

- [x] 3.1 Implement `features/carpool/service.py`: `parse_departure_time`, `upsert_offer`, `toggle_ride`, `withdraw`, `release_absent`, `clear_session`, `board`, `is_open`; verify `tests/test_carpool.py` covers: `parse_departure_time` with `18:15`, `8:05`, `18.75`, `25:00` and a time equal to or after start, empty and 101-char departure place rejected, `board` sorted by departure time, seats out of 1-8 and below current passengers rejected, driver removed from another car when offering, join, leave, full car, other car, own car, withdraw returns passengers, withdraw without offer returns None, release of passenger and of driver, clear on cancel, `is_open` before and after start time and for cancelled sessions

## 4. Telegram adapter

- [x] 4.1 Implement `render` and `refresh` in `features/carpool/handlers.py` (HTML-escaped names, no mentions in the board, `message is not modified` ignored, no keyboard when closed or cancelled); verify a unit test on `render` escapes `<b>` in names and departure place and shows departure place, time and free seats per car
- [ ] 4.2 Implement callbacks `cp:j:<offer_id>` and `cp:w:<session_id>` with `is_open` and registered-player checks and Italian alerts ("Auto piena", "Sei già in un'altra auto", "Non hai offerte da ritirare", "Passaggi chiusi"), and the withdraw notice mentioning passengers in the passaggi topic; verify manually in the test group
- [ ] 4.3 Implement the private offer conversation started by `/start cp_<session_id>` (seat keyboard `cpo:<session_id>:<n>`, then required departure place, then required departure time; an invalid value repeats the same step with the reason), registered in a handler group ahead of roster's `/start`; verify plain `/start` and `/start registrami` still reach roster and the full offer flow updates the group message

## 5. Jobs

- [ ] 5.1 Implement `features/carpool/jobs.py`: `publish` into the passaggi topic (skip with warning when not configured, store `carpool_message_id`), 07:00 daily job, `run_once` close at start time named `carpool-close-<session_id>`, startup catch-up (publish missing for today if not started, re-schedule closes, close-refresh started ones); wire it in `register(app)` and in `app.py`; verify a service-level test for "sessions needing a carpool message" and a manual restart check in the test group

## 6. Integrations

- [ ] 6.1 In `features/field_attendance/handlers.py` call `carpool.release_absent` after an Assente vote and after `toggle_admin` returns `False`, send the withdraw notice when passengers are returned, then `refresh`; retracted votes do nothing; verify manually: passenger and driver voting Assente in the test group
- [ ] 6.2 In `features/schedule/handlers.py`: on cancel call `clear_session` + `refresh`; on extra session created for today before its start call `carpool.publish`; on `edit_session` call `refresh` and replace the close job; verify manually each of the three flows in the test group

## 7. Checks

- [x] 7.1 Run `uv run pytest`, `uv run ruff check --fix && uv run ruff format`, `uv run mypy src`; verify all pass

## Workflow follow-up

- Archive `add-team-bot` before archiving this change: the `group-topics` delta modifies a requirement that main specs get only from that archive.
