from datetime import UTC, datetime
from typing import Annotated, Sequence

from fastapi import Depends, HTTPException, status

from app.models.expedition import Expedition, ExpeditionStatus
from app.models.user import User
from app.repos.expedition_member_repository import ExpeditionMemberRepository
from app.repos.expedition_repository import ExpeditionRepository
from app.repos.user_repository import UserRepository


class ExpeditionService:
    def __init__(
        self,
        expedition_repo: Annotated[ExpeditionRepository, Depends()],
        expedition_member_repo: Annotated[
            ExpeditionMemberRepository,
            Depends(),
        ],
        user_repo: Annotated[UserRepository, Depends()],
    ) -> None:
        self.expedition_repo = expedition_repo
        self.expedition_member_repo = expedition_member_repo
        self.user_repo = user_repo

    async def create(
        self,
        *,
        title: str,
        start_at: datetime,
        capacity: int,
        chief: User,
        description: str | None = None,
    ) -> Expedition:
        expedition = self.expedition_repo.create(
            title=title,
            start_at=start_at,
            capacity=capacity,
            chief=chief,
            description=description,
        )

        await self.expedition_repo.db.commit()

        return expedition

    async def fetch_all(self, user: User | int) -> Sequence[Expedition]:
        return (await self.expedition_repo.fetch_all(user=user)).fetchall()

    async def get_by_id(self, id: int) -> Expedition | None:
        return await self.expedition_repo.get_by_id(id)

    async def get_chiefs_expedition(
        self, expedition: Expedition | int, chief: User | int
    ) -> Expedition | None:
        return await self.expedition_repo.get_chiefs_expedition(
            expedition, chief
        )

    async def update_expedition_status(
        self, *, expedition: Expedition, new_status: ExpeditionStatus
    ) -> None:
        await self.expedition_repo.lock_for_update([expedition.id])

        try:
            await self._validate_expedition_status_update(
                expedition, new_status
            )
        except ValueError as e:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(e),
            )

        await self.expedition_repo.update_expedition_status(
            expedition, new_status
        )

        await self.expedition_repo.db.commit()

    async def _validate_ready_to_active(self, expedition: Expedition):
        if expedition.start_at > datetime.now(tz=UTC):
            raise ValueError(
                (
                    "Expedition cannot be started before "
                    f"{expedition.start_at}"
                )
            )

        confirmed_expedition_members = await self.expedition_member_repo.get_confirmed_members_of_expedition(
            expedition
        )

        user_ids = [
            expedition_member.user_id
            for expedition_member in confirmed_expedition_members
        ]
        await self.user_repo.lock_for_update(user_ids)

        confirmed_members_count = len(confirmed_expedition_members)

        if confirmed_members_count < 2:
            raise ValueError(
                "Expedition should have at least 2 confirmed members"
            )

        if confirmed_members_count > expedition.capacity:
            raise ValueError(
                (
                    "Expedition have too much confirmed members: "
                    f"{confirmed_members_count} and "
                    f"capacity is {expedition.capacity}"
                )
            )

        if len(
            await self.expedition_repo.get_members_expeditions(
                member_ids=user_ids,
                exclude_expeditions=[expedition.id],
            ),
        ):
            raise ValueError(
                "Some members of the expedition have active one right now",
            )

    async def _validate_expedition_status_update(
        self, expedition: Expedition, new_status: ExpeditionStatus
    ):
        from_status = expedition.status

        if new_status == ExpeditionStatus.DRAFT:
            raise ValueError("Expedition cannot be moved to status DRAFT")

        if new_status == ExpeditionStatus.READY:
            if from_status in {
                ExpeditionStatus.ACTIVE,
                ExpeditionStatus.FINISHED,
            }:
                raise ValueError("Expedition should not be ACTIVE or FINISHED")

        if new_status == ExpeditionStatus.ACTIVE:
            if from_status != ExpeditionStatus.READY:
                raise ValueError("Expedition should have status READY")

            await self._validate_ready_to_active(expedition)

        if new_status == ExpeditionStatus.FINISHED:
            if from_status != ExpeditionStatus.ACTIVE:
                raise ValueError("Expedition should have status ACTIVE")
