# Tasks

## 1. Poll pin (field-attendance)

- [x] 1.1 `publish_poll` pins the poll without notification; `close_poll` unpins it; Telegram errors are logged, never raised; `pinChatMessage`/`unpinChatMessage` in the fake Telegram; scenario tests
- [x] 1.2 Document the "pin messages" permission in README and CLAUDE.md setup

## 2. Duty tasks (equipment-duty)

- [x] 2.1 `duty_text` appends the duty list, used by close and `/responsabili`; scenario test

## 3. Checks

- [x] 3.1 Run `uv run pytest`, `uv run ruff check`, `uv run ruff format --check`, `uv run mypy src`
