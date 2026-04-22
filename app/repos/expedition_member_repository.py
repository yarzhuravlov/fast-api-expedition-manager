from datetime import UTC, datetime
from typing import Sequence

from sqlalchemy import ScalarResult, select, update
from sqlalchemy.orm import selectinload
from sqlalchemy.sql.base import ExecutableOption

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

    async def fetch_all(
        self,
        *,
        user: User | int | None = None,
    ) -> ScalarResult[ExpeditionMember]:

        stmt = select(ExpeditionMember)

        if user is not None:
            user_id = user if isinstance(user, int) else user.id
            stmt = stmt.where(
                ExpeditionMember.user_id == user_id,
            )

        stmt = stmt.distinct()

        return await self.db.scalars(stmt)

    async def get(
        self,
        *,
        id: int | None = None,
        user: User | int | None = None,
        expedition: Expedition | int | None = None,
        load_user: bool = False,
        load_expedition: bool = False,
    ) -> Sequence[ExpeditionMember]:
        stmt = select(ExpeditionMember)

        if id is not None:
            stmt = stmt.where(ExpeditionMember.id == id)

        if user is not None:
            user_id = user if isinstance(user, int) else user.id
            stmt = stmt.where(ExpeditionMember.user_id == user_id)

        if expedition is not None:
            expedition_id = (
                expedition if isinstance(expedition, int) else expedition.id
            )
            stmt = stmt.where(ExpeditionMember.expedition_id == expedition_id)

        options: list[ExecutableOption] = []
        if load_user:
            options.append(selectinload(ExpeditionMember.user))

        if load_expedition:
            options.append(selectinload(ExpeditionMember.expedition))

        if options:
            stmt = stmt.options(*options)

        return (await self.db.scalars(stmt)).fetchall()

    async def get_confirmed_members_of_expedition(
        self, expedition: Expedition | int
    ) -> Sequence[ExpeditionMember]:
        expedition_id = (
            expedition if isinstance(expedition, int) else expedition.id
        )

        query = select(ExpeditionMember).where(
            ExpeditionMember.expedition_id == expedition_id,
            ExpeditionMember.state == InvitationState.CONFIRMED,
        )

        return (await self.db.scalars(query)).fetchall()

    async def update_status(
        self,
        expedition_member: ExpeditionMember | int,
        new_state: InvitationState,
    ):
        expedition_member_id = (
            expedition_member
            if isinstance(expedition_member, int)
            else expedition_member.id
        )
        await self.db.execute(
            update(ExpeditionMember)
            .where(ExpeditionMember.id == expedition_member_id)
            .values(
                state=new_state,
                confirmed_at=datetime.now(UTC),
            )
        )
        await self.db.flush()
