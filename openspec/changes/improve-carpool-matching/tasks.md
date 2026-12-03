# Tasks

## 1. Data

- [x] 1.1 Add `shower_after` to `CarpoolOffer` and the `CarpoolRequest` model; write the Alembic migration with native `op.add_column` (no batch)

## 2. Service and UI

- [x] 2.1 `upsert_offer` stores `shower`; new `upsert_request` / `withdraw_request`; joining a car, offering, absence and cancellation drop the request; `board` lists requests
- [x] 2.2 Offer conversation asks shower (`cps:<session_id>:0|1`) after seats; `/start cpr_<session_id>` asks the departure place; withdraw button removes offer or request
- [x] 2.3 Info message of the field poll: time and place on separate lines
- [x] 2.4 Link the place to Google Maps in the info message via shared `core/places.py::place_link` (also used by `/allenamento`), link preview off

## 3. Checks

- [x] 3.1 Scenario tests for every new scenario; `uv run pytest`, `ruff`, `mypy src` pass
- [ ] 3.2 Manual check in the test group: offer with shower, request, join removes request, withdraw request
