from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.api.v1.deps import ChiefUser
from app.schemas.expedition import ExpeditionBase, ExpeditionDetails
from app.services.expedition_service import ExpeditionService


router = APIRouter(prefix="/expeditions", tags=["expeditions"])


@router.post(
    "/",
    response_model=ExpeditionDetails,
    status_code=status.HTTP_201_CREATED,
)
async def create_expedition(
    chief: ChiefUser,
    expedition_data: ExpeditionBase,
    expedition_service: Annotated[ExpeditionService, Depends()],
):
    expedition = await expedition_service.create(
        title=expedition_data.title,
        start_at=expedition_data.start_at,
        capacity=expedition_data.capacity,
        chief=chief,
        description=expedition_data.description,
    )

    return expedition
