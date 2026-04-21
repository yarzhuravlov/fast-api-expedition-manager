from datetime import datetime
from typing import Sequence

from sqlalchemy import ScalarResult, or_, select, update
from sqlalchemy.orm import selectinload
from sqlalchemy.sql.base import ExecutableOption

from app.models.expedition import Expedition, ExpeditionStatus
from app.models.expedition_member import ExpeditionMember, InvitationState
from app.models.user import User
from app.repos.base import BaseRepository


class ExpeditionRepository(BaseRepository):
    def create(
        self,
        /,
        title: str,
        start_at: datetime,
        capacity: int,
        chief: User,
        description: str | None = None,
    ) -> Expedition:
        expedition = Expedition(
            title=title,
            description=description,
            start_at=start_at,
            capacity=capacity,
            chief=chief,
        )

        self.db.add(expedition)
        return expedition

    async def fetch_all(
        self,
        *,
        user: User | int | None = None,
    ) -> ScalarResult[Expedition]:

        stmt = select(Expedition)

        if user is not None:
            user_id = user if isinstance(user, int) else user.id
            stmt = stmt.where(
                or_(
                    Expedition.chief_id == user_id,
                    Expedition.members.any(User.id == user_id),
                )
            )

        stmt = stmt.distinct()

        return await self.db.scalars(stmt)

    async def get_by_id(
        self, id: int, *, load_members: bool = False
    ) -> Expedition | None:
        options: list[ExecutableOption] = []

        if load_members:
            options.append(selectinload(Expedition.members))

        stmt = select(Expedition).where(Expedition.id == id)

        if options:
            stmt = stmt.options(*options)

        return await self.db.scalar(stmt)

    async def lock_for_update(self, expedition_ids: list[int]):
        await self.db.execute(
            select(Expedition)
            .where(
                Expedition.id.in_(expedition_ids),
            )
            .with_for_update()
            .order_by(Expedition.id)
        )

    async def get_chiefs_expedition(
        self,
        expedition: Expedition | int,
        chief: User | int,
    ) -> Expedition | None:
        expedition_id = (
            expedition if isinstance(expedition, int) else expedition.id
        )
        chief_id = chief if isinstance(chief, int) else chief.id

        return await self.db.scalar(
            select(Expedition).where(
                Expedition.id == expedition_id,
                Expedition.chief_id == chief_id,
            )
        )

    async def get_members_expeditions(
        self,
        member_ids: list[int],
        exclude_expeditions: list[Expedition | int] | None = None,
    ) -> Sequence[Expedition]:
        member_exists_stmt = (
            select(ExpeditionMember.id)
            .where(
                ExpeditionMember.expedition_id == Expedition.id,
                ExpeditionMember.user_id.in_(member_ids),
                ExpeditionMember.state == InvitationState.CONFIRMED,
            )
            .exists()
        )

        query = select(Expedition).where(
            Expedition.status == ExpeditionStatus.ACTIVE,
            Expedition.id.not_in(
                exclude_expeditions if exclude_expeditions else []
            ),
            member_exists_stmt,
        )

        return (await self.db.scalars(query)).fetchall()

    async def update_expedition_status(
        self, expedition: Expedition, new_status: ExpeditionStatus
    ) -> None:
        await self.db.execute(
            update(Expedition)
            .where(Expedition.id == expedition.id)
            .values(status=new_status)
        )
