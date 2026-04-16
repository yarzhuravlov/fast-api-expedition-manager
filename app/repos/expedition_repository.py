from datetime import datetime

from app.models.expedition import Expedition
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
