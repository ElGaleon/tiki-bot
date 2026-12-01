# Tasks

## 1. Data

- [x] 1.1 Add `GymPlan` and `EquipmentDuty` to `db/models.py` and an Alembic migration with only `create_table`/`drop_table`; verify `uv run alembic upgrade head` and `downgrade -1` on a copy of `data/bot.db`

## 2. Gym plan (gym-plan)

- [x] 2.1 `features/gym_plan/service.py`: `is_allowed`, `add`, `latest`; verify unit tests for allowed/refused names and MIME types and that `latest` returns the newest
- [x] 2.2 `features/gym_plan/handlers.py`: `/scheda` and the `/scheda_aggiungi` conversation; wire in `app.py` and the command menus; verify scenario tests for every `gym-plan` scenario

## 3. Equipment duty (equipment-duty)

- [x] 3.1 `features/equipment/service.py`: pure `pick` and `assign` (pool from `stats.compute`, duty counts, persist); verify unit tests for pool with ties, tier filling and fewer than 4 present
- [x] 3.2 Call `assign` from `close_poll` in the same transaction as `poll_closed` and send the mention message in the campo topic; verify scenario tests for every `equipment-duty` scenario

## 4. Checks

- [x] 4.1 Update README commands; run `uv run pytest`, `uv run ruff check`, `uv run ruff format --check`, `uv run mypy src`
