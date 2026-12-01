# Tasks

## 1. Harness

- [x] 1.1 Add optional `request: BaseRequest | None` to `build_application` and pass it to the builder; verify `tests/test_app.py` still passes and production startup is unchanged (`request` defaults to `None`)
- [x] 1.2 Implement `tests/scenarios/fake_telegram.py` (`FakeTelegram`: call log, message store per chat/thread, `sendMessage`, `sendPoll`, `editMessageText`, `editMessageReplyMarkup` with "message is not modified", `stopPoll`, `answerCallbackQuery`, `setMessageReaction`, `setMyCommands`, `deleteMessage`, `getMe`, `getChatAdministrators`, `getChatMember`, explicit failure on unknown methods); verify a unit test for send, edit, not-modified and unknown method
- [x] 1.3 Implement `tests/scenarios/world.py` (frozen clock via `timeutil.datetime`, `World` fixture with tmp_path DB, mocked `ctx.http`, admin clock, users, `say`, `location`, `photo`, `vote`, `click` by button label incl. URL deep links, `run_job`, `day`, `restart`, high-level setup helpers driven through real handlers); verify a smoke test: `/start` in private gets the help text and `/registrami` registers a player

## 2. Coverage guard

- [x] 2.1 Implement `covers` decorator, spec parser and `test_spec_coverage` (all non-archived specs, dedup, `EXCLUDED` with reasons, stale exclusions fail) plus a parser test on a sample spec; verify it lists every currently uncovered scenario before scenario tests exist
- [x] 2.2 Add `test_fixed_times_match_specs`; verify it fails with the current `POLL_OPEN_AT = 16:00` and passes with `07:00`

## 3. Scenarios by capability (one `test_<capability>.py` each, every test decorated with `covers`)

- [x] 3.1 `group-topics` and chat guard: topic binding (palestra, passaggi), invalid role, non admin, other group ignored, missing topic at 07:00; verify tests pass
- [x] 3.2 `team-roster`: full registration, command in group, re-registration, invalid date, unknown voter auto-created, later registration keeps history, non admin refused, admin losing rights mid-correction, admin sets birthday; verify tests pass
- [x] 3.3 `field-training-schedule`: recurring create and deactivate, single-session move, same-day extra, cancel before and during the poll window, season (set, inverted, non admin, show, end, shortened, poll kept, start, extra outside), Maps links (long, short, no coords, short link timeout), end time (range in all three flows, missing end, end before start, recurrence edit propagation, display with and without end); verify tests pass
- [x] 3.4 `field-attendance`: 07:00 poll with and without training, restart in window, answer change, retract, admin override, 13:00 ping some/none, 15:00 close, restart after 15:00, correction after close, weather unavailable; verify tests pass
- [x] 3.5 `field-carpool`: 07:00 message, car order, restart, same-day extra, full offer flow via deep link, invalid and late time, missing place, unregistered, offer while passenger, join, full, other car, leave, last seat, withdraw with passengers, withdraw without offer, absent passenger, absent driver, retracted vote, cancellation, button after start, close at start; verify tests pass
- [x] 3.6 `gym-attendance`: first photo, second photo same day, other topic, forwarded photo, weekly target above 100%, no finished week, admin correction; verify tests pass
- [x] 3.7 `attendance-stats`: mid-month leaderboard, valid and inverted range, cancelled training excluded, monthly summary with tie and with no attendance; verify tests pass
- [x] 3.8 `birthdays` and `pastry-duty`: one birthday, none, 29 February, automatic pastry entry, penance, done, reminder in poll message, empty list; verify tests pass
- [x] 3.9 `training-lookup`: today, two-digit year, cancelled, none, beyond horizon, outside season, no args, impossible date, free text; verify tests pass

## 4. Day flows

- [x] 4.1 `test_day_flows.py`: normal training day end to end, cancelled with poll and carpool open, varied with poll and carpool open, admin corrections of attendance (after close, overriding later votes, absent removes from car) and gym; verify tests pass

## 5. Checks

- [x] 5.1 Run `uv run pytest` (scenario failures that reveal real bugs marked `xfail(strict=True)` with a note and listed in the final report), `uv run ruff check`, `uv run ruff format --check`, `uv run mypy src`; verify `test_spec_coverage` passes with no unexpected gaps
