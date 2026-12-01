"""HTML-safe user mentions."""

from html import escape

from ultimate_bot.db.models import Player


def mention(telegram_user_id: int, name: str) -> str:
    return f'<a href="tg://user?id={telegram_user_id}">{escape(name)}</a>'


def mention_player(player: Player) -> str:
    return mention(player.telegram_user_id, player.full_name)
