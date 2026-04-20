from typing import Annotated

from fastapi import Depends, HTTPException, status

from app.models.expedition import Expedition
from app.models.expedition_member import ExpeditionMember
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
        existing_expedition_member = (
            await self.expedition_member_repo.get_expedition_member(
                expedition, user
            )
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
