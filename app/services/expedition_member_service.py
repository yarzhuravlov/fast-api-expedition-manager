from typing import Annotated, Sequence

from fastapi import Depends, HTTPException, status

from app.models.expedition import Expedition
from app.models.expedition_member import ExpeditionMember, InvitationState
from app.models.user import User
from app.repos.expedition_member_repository import ExpeditionMemberRepository


class ExpeditionMemberService:
    def __init__(
        self,
        expedition_member_repo: Annotated[
            ExpeditionMemberRepository, Depends()
        ],
    ) -> None:
        self.expedition_member_repo = expedition_member_repo

    async def create(
        self,
        *,
        expedition: Expedition | int,
        user: User | int,
    ) -> ExpeditionMember:
        existing_expedition_member = await self.expedition_member_repo.get(
            expedition=expedition, user=user
        )

        if existing_expedition_member:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    "Expedition member record for this user and expedition "
                    "already exists"
                ),
            )

        expedition_member = await self.expedition_member_repo.create(
            expedition=expedition, user=user
        )
        await self.expedition_member_repo.db.commit()

        return expedition_member

    async def get(
        self,
        *,
        id: int | None = None,
        user: User | int | None = None,
        expedition: Expedition | int | None = None,
        load_user: bool = False,
        load_expedition: bool = False,
    ) -> Sequence[ExpeditionMember]:
        return await self.expedition_member_repo.get(
            id=id,
            user=user,
            expedition=expedition,
            load_expedition=load_expedition,
            load_user=load_user,
        )

    async def update_status(
        self,
        expedition_member: ExpeditionMember,
        new_state: InvitationState,
    ):
        if new_state == InvitationState.INVITED:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Can't set invitation status to INVITED",
            )

        if expedition_member.state != InvitationState.INVITED:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Expedition Member can't be updated",
            )

        await self.expedition_member_repo.update_status(
            expedition_member, new_state
        )

        await self.expedition_member_repo.db.commit()
        await self.expedition_member_repo.db.refresh(expedition_member)
