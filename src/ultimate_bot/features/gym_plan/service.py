"""Gym plan: admins upload a PDF/XLSX, everyone fetches the newest one."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ultimate_bot.db.models import GymPlan

ALLOWED_EXTENSIONS = (".pdf", ".xlsx")
ALLOWED_MIME_TYPES = (
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
)


def is_allowed(file_name: str | None, mime_type: str | None) -> bool:
    return (file_name or "").lower().endswith(ALLOWED_EXTENSIONS) or mime_type in ALLOWED_MIME_TYPES


async def add(session: AsyncSession, file_id: str, file_name: str, uploaded_by: int) -> GymPlan:
    plan = GymPlan(file_id=file_id, file_name=file_name[:255], uploaded_by=uploaded_by)
    session.add(plan)
    await session.flush()
    return plan


async def latest(session: AsyncSession) -> GymPlan | None:
    result = await session.execute(select(GymPlan).order_by(GymPlan.id.desc()).limit(1))
    return result.scalar_one_or_none()
