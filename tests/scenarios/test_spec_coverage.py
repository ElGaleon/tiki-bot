from datetime import time

from tests.scenarios.coverage import COVERED, Key, all_scenarios, parse_spec
from ultimate_bot import config

# Scenarios that cannot be reproduced through the scenario harness, with the reason.
EXCLUDED: dict[Key, str] = {
    # Remove when implementing openspec/changes/add-match-scorer-app.
    key: "add-match-scorer-app not implemented yet"
    for key in all_scenarios()
    if key[0] == "match-scoring"
}

SAMPLE = """# Spec Delta

## ADDED Requirements

### Requirement: Uno
Testo.

#### Scenario: A
- **WHEN** x
- **THEN** y

#### Scenario: B
- **WHEN** x
- **THEN** y

## REMOVED Requirements

### Requirement: Vecchio
**Reason**: r

#### Scenario: Ignorato
- **WHEN** x
- **THEN** y
"""


def test_parser_reads_requirements_and_skips_removed() -> None:
    assert parse_spec("cap", SAMPLE) == {("cap", "Uno", "A"), ("cap", "Uno", "B")}


def test_every_spec_scenario_has_a_test() -> None:
    scenarios = all_scenarios()
    assert len(scenarios) > 100, "spec parser found too few scenarios"
    missing = sorted(scenarios - COVERED - EXCLUDED.keys())
    assert not missing, "scenarios without a test:\n" + "\n".join(" / ".join(k) for k in missing)


def test_no_stale_coverage_or_exclusions() -> None:
    scenarios = all_scenarios()
    stale = sorted((COVERED | EXCLUDED.keys()) - scenarios)
    assert not stale, "covers()/EXCLUDED name unknown scenarios:\n" + "\n".join(
        " / ".join(k) for k in stale
    )


def test_fixed_times_match_specs() -> None:
    assert time(16, 0) == config.POLL_OPEN_AT  # the day before
    assert time(7, 0) == config.CARPOOL_OPEN_AT
    assert time(13, 0) == config.POLL_PING_AT
    assert time(15, 0) == config.POLL_CLOSE_AT
    assert time(9, 0) == config.BIRTHDAYS_AT
    assert time(9, 0) == config.MONTHLY_SUMMARY_AT
    assert time(0, 5) == config.MATERIALIZE_AT
