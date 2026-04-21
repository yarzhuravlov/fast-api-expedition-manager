from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.v1.deps import ChiefsExpedition, ChiefUser
from app.schemas.expedition import (
    ExpeditionBase,
    ExpeditionDetails,
    ExpeditionPartial,
)
from app.schemas.expedition_member import (
    ExpeditionMemberBase,
    ExpeditionMemberDetails,
)
from app.services.expedition_member_service import ExpeditionMemberService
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


@router.post(
    "/{expedition_id}/expedition_members/",
    response_model=ExpeditionMemberDetails,
    status_code=status.HTTP_201_CREATED,
)
async def add_expedition_member(
    expedition: ChiefsExpedition,
    expedition_member_data: ExpeditionMemberBase,
    expedition_member_service: Annotated[ExpeditionMemberService, Depends()],
):
    expedition_member = await expedition_member_service.create(
        expedition=expedition,
        user=expedition_member_data.user_id,
    )

    return expedition_member


@router.patch(
    "/{expedition_id}/",
)
async def update_expedition(
    expedition: ChiefsExpedition,
    expedition_data: ExpeditionPartial,
    expedition_service: Annotated[ExpeditionService, Depends()],
):
    if expedition_data.status:
        await expedition_service.update_expedition_status(
            expedition=expedition, new_status=expedition_data.status
        )
    else:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only status field can be updated",
        )
