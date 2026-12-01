"""09:00 birthday wishes in the general topic; birthday people go on pastry duty."""

from ultimate_bot.config import BIRTHDAYS_AT
from ultimate_bot.core.mention import mention_player
from ultimate_bot.core.timeutil import today
from ultimate_bot.core.types import App, Ctx, app_ctx
from ultimate_bot.features.birthdays import service
from ultimate_bot.features.pastry import service as pastry
from ultimate_bot.features.topics import service as topics


async def birthday_job(context: Ctx) -> None:
    ctx = app_ctx(context)
    async with ctx.db.begin() as db:
        people = await service.birthdays_on(db, today())
        target = await topics.get_topic(db, topics.GENERALE)
        for p in people:
            await pastry.add_birthday(db, p.id, today())
    if not people or target is None:
        return
    names = ", ".join(mention_player(p) for p in people)
    await context.bot.send_message(
        ctx.group_id,
        f"🎉🎂 Tanti auguri a {names}! 🥳\n🧁 Al prossimo allenamento si festeggia con le paste!",
        message_thread_id=target.thread_id,
    )


def register(app: App) -> None:
    assert app.job_queue is not None
    app.job_queue.run_daily(birthday_job, BIRTHDAYS_AT, name="birthdays")
