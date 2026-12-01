"""Link tests to OpenSpec scenarios and read the scenarios from the spec files."""

import re
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import TypeVar

Key = tuple[str, str, str]  # (capability, requirement, scenario)
F = TypeVar("F", bound=Callable[..., object])

ROOT = Path(__file__).resolve().parents[2]
COVERED: set[Key] = set()

_REQUIREMENT = re.compile(r"^### Requirement:\s*(.+?)\s*$")
_SCENARIO = re.compile(r"^#### Scenario:\s*(.+?)\s*$")
_SECTION = re.compile(r"^## (.+?)\s*$")


def covers(capability: str, requirement: str, *scenarios: str) -> Callable[[F], F]:
    """Mark a test as the proof of one or more scenarios of a requirement."""
    assert scenarios, "name at least one scenario"

    def mark(fn: F) -> F:
        COVERED.update((capability, requirement, s) for s in scenarios)
        return fn

    return mark


def parse_spec(capability: str, text: str) -> set[Key]:
    keys: set[Key] = set()
    requirement: str | None = None
    removed = False
    for line in text.splitlines():
        if m := _SECTION.match(line):
            removed = m.group(1).strip().upper().startswith("REMOVED")
            requirement = None
        elif m := _REQUIREMENT.match(line):
            requirement = None if removed else m.group(1)
        elif (m := _SCENARIO.match(line)) and requirement is not None:
            keys.add((capability, requirement, m.group(1)))
    return keys


def spec_files(root: Path = ROOT) -> Iterable[Path]:
    yield from (root / "openspec" / "specs").glob("**/spec.md")
    for path in (root / "openspec" / "changes").glob("*/specs/**/spec.md"):
        if "archive" not in path.relative_to(root / "openspec" / "changes").parts:
            yield path


def all_scenarios(root: Path = ROOT) -> set[Key]:
    keys: set[Key] = set()
    for path in spec_files(root):
        keys |= parse_spec(path.parent.name, path.read_text(encoding="utf-8"))
    return keys
