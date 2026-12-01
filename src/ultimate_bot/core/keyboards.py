"""Inline keyboard builders shared by admin flows."""

from collections.abc import Sequence

from telegram import InlineKeyboardButton, InlineKeyboardMarkup

from ultimate_bot.db.models import Player


def grid(buttons: Sequence[InlineKeyboardButton], cols: int = 2) -> InlineKeyboardMarkup:
    rows = [list(buttons[i : i + cols]) for i in range(0, len(buttons), cols)]
    return InlineKeyboardMarkup(rows)


def player_picker(players: Sequence[Player], prefix: str) -> InlineKeyboardMarkup:
    """One button per player with callback_data '<prefix>:<player_id>'."""
    return grid(
        [InlineKeyboardButton(p.full_name, callback_data=f"{prefix}:{p.id}") for p in players]
    )


def callback_ints(data: str | None) -> list[int]:
    """Parse 'prefix:1:2' into [1, 2]."""
    if not data:
        return []
    return [int(part) for part in data.split(":")[1:]]
