# Tasks

## 1. Join requests (team-roster)

- [x] 1.1 `ChatJoinRequestHandler` in `features/roster/handlers.py`: approve registered users, otherwise private message with the registration button; approve a pending request after `/registrami` completes, ignoring "no request" errors; verify scenario tests for every new `team-roster` scenario
- [x] 1.2 Document the invite link and the bot's invite permission in README

## 2. Checks

- [x] 2.1 Run `uv run pytest`, `uv run ruff check`, `uv run ruff format --check`, `uv run mypy src`
