from typing import Sequence

from sqlalchemy import select
from sqlalchemy.orm import joinedload

from app.models.expedition import Expedition
from app.models.expedition_member import ExpeditionMember, InvitationState
from app.models.user import User
from app.repos.base import BaseRepository


class ExpeditionMemberRepository(BaseRepository):
    async def create(
        self,
        *,
        expedition: Expedition | int,
        user: User | int,
    ):
        expedition_id = (
            expedition if isinstance(expedition, int) else expedition.id
        )
        user_id = user if isinstance(user, int) else user.id

        expedition_member = ExpeditionMember(
            user_id=user_id,
            expedition_id=expedition_id,
        )

        self.db.add(expedition_member)
        await self.db.flush()

        return expedition_member

    async def get_expedition_member(
        self,
        expedition: Expedition | int,
        user: User | int,
    ) -> ExpeditionMember | None:
        expedition_id = (
            expedition if isinstance(expedition, int) else expedition.id
        )
        user_id = user if isinstance(user, int) else user.id

        return await self.db.scalar(
            select(ExpeditionMember).where(
                ExpeditionMember.expedition_id == expedition_id,
                ExpeditionMember.user_id == user_id,
            )
        )

    async def get_confirmed_members_of_expedition(
        self, expedition: Expedition | int
    ) -> Sequence[ExpeditionMember]:
        expedition_id = (
            expedition if isinstance(expedition, int) else expedition.id
        )

        query = (
            select(ExpeditionMember)
            .where(
                ExpeditionMember.expedition_id == expedition_id,
                ExpeditionMember.state == InvitationState.CONFIRMED,
            )
            .options(joinedload(ExpeditionMember.user))
        )

        return (await self.db.scalars(query)).fetchall()
