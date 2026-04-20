from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.v1.deps import MembersInvitation
from app.schemas.expedition_member import (
    ExpeditionMemberDetails,
    ExpeditionMemberPartial,
)
from app.services.expedition_member_service import ExpeditionMemberService


router = APIRouter(prefix="/expedition_members", tags=["expedition members"])


@router.patch(
    "/{expedition_member_id}/",
    response_model=ExpeditionMemberDetails,
)
async def update_expedition_member(
    members_invitation: MembersInvitation,
    expedition_member_data: ExpeditionMemberPartial,
    expedition_member_service: Annotated[ExpeditionMemberService, Depends()],
):
    if expedition_member_data.state:
        await expedition_member_service.update_status(
            members_invitation,
            expedition_member_data.state,
        )
    else:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Other fields cannot be updated",
        )

    return members_invitation
