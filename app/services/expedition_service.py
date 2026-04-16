from datetime import datetime
from typing import Annotated

from fastapi import Depends

from app.models.expedition import Expedition
from app.models.user import User
from app.repos.expedition_repository import ExpeditionRepository


class ExpeditionService:
    def __init__(
        self,
        expedition_repo: Annotated[ExpeditionRepository, Depends()],
    ) -> None:
        self.expedition_repo = expedition_repo

    async def create(
        self,
        *,
        title: str,
        start_at: datetime,
        capacity: int,
        chief: User,
        description: str | None,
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
