from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

from app.models.expedition import ExpeditionStatus
from app.schemas.user import UserRead


class ExpeditionBase(BaseModel):
    title: str
    description: str | None = None
    start_at: datetime
    capacity: int = Field(..., ge=1)

    model_config = ConfigDict()


class ExpeditionRead(ExpeditionBase):
    id: int
    end_at: str | None
    status: ExpeditionStatus
    chief_id: int


class ExpeditionDetails(ExpeditionRead):
    chief: UserRead


class ExpeditionPartial(BaseModel):
    status: Optional[ExpeditionStatus]
