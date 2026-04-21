import asyncio
from typing import Callable, AsyncContextManager

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_session_factory
from app.core.websocket import manager
from app.models.expedition import Expedition
from app.models.user import User
from app.repos.expedition_member_repository import ExpeditionMemberRepository
from app.repos.expedition_repository import ExpeditionRepository
from app.repos.user_repository import UserRepository


class NotificationService:
    def __init__(
        self, session_factory: Callable[[], AsyncContextManager[AsyncSession]]
    ) -> None:
        self.session_factory = session_factory

    async def notify_new_invitation(self, expedition_id: int):
        async with self.session_factory() as db:
            expedition_repo = ExpeditionRepository(db)
            expedition = await expedition_repo.get_by_id(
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

    async def notify_member_confirmed(
        self,
        member_who_confirmed_id: int,
        expedition_id: int,
    ):
        async with self.session_factory() as db:
            expedition_repo = ExpeditionRepository(db)
            users_repo = UserRepository(db)

            expedition = await expedition_repo.get_by_id(
                expedition_id, load_members=True
            )
            user_who_confirmed = await users_repo.get_by_id(
                member_who_confirmed_id
            )

            assert isinstance(expedition, Expedition)
            assert isinstance(user_who_confirmed, User)

            users_to_notify = {
                member.id
                for member in expedition.members
                if member.id != member_who_confirmed_id
            }
            users_to_notify.add(expedition.chief_id)

            await manager.broadcast_to_users(
                users_to_notify,
                "member_confirmed",
                {
                    "message": (
                        f"Member {user_who_confirmed.name} "
                        "confirmed membership "
                        f"in expedition '{expedition.title}'"
                    ),
                    "expedition_id": expedition_id,
                },
            )

    async def notify_expedition_status_changed(self, expedition_id: int):
        async with self.session_factory() as db:
            expedition_repo = ExpeditionRepository(db)
            expedition_member_repo = ExpeditionMemberRepository(db)

            [confirmed_expedition_members, expedition] = await asyncio.gather(
                expedition_member_repo.get_confirmed_members_of_expedition(
                    expedition_id
                ),
                expedition_repo.get_by_id(expedition_id),
            )

            assert isinstance(confirmed_expedition_members, list)
            assert isinstance(expedition, Expedition)

            users_to_notify = [
                expedition_member.user_id
                for expedition_member in confirmed_expedition_members
            ]

            await manager.broadcast_to_users(
                users_to_notify,
                "expedition_status",
                {
                    "message": (
                        f"Status of expedition '{expedition.title}' "
                        f"changed to {expedition.status.value}"
                    ),
                    "expedition_id": expedition.id,
                },
            )


def get_notification_service(
    session_factory: Callable[[], AsyncContextManager[AsyncSession]] = Depends(
        get_session_factory
    ),
) -> NotificationService:
    return NotificationService(session_factory=session_factory)
