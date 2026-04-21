from typing import Callable, AsyncContextManager

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import AsyncSessionLocal, get_session_factory
from app.core.websocket import manager
from app.repos.expedition_repository import ExpeditionRepository


class NotificationService:
    def __init__(
        self, session_factory: Callable[[], AsyncContextManager[AsyncSession]]
    ) -> None:
        self.session_factory = session_factory

    async def notify_new_invitation(self, expedition_id: int):
        async with self.session_factory() as db:
            exp_repo = ExpeditionRepository(db)
            expedition = await exp_repo.get_by_id(
                expedition_id,
                load_members=True,
            )

            if not expedition:
                return

            user_ids = [m.id for m in expedition.members]

            await manager.broadcast_to_users(
                user_ids=user_ids,
                event="member_invited",
                data={
                    "message": (
                        "New expedition member added to expedition "
                        f"'{expedition.title}'"
                    ),
                    "expedition_id": expedition_id,
                },
            )


def get_notification_service(
    session_factory: Callable[[], AsyncContextManager[AsyncSession]] = Depends(
        get_session_factory
    ),
) -> NotificationService:
    return NotificationService(session_factory=session_factory)
