from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status

from app.api.v1.deps import MemberUser, MembersInvitation
from app.schemas.expedition_member import (
    ExpeditionMemberDetails,
    ExpeditionMemberPartial,
    ExpeditionMemberRead,
)
from app.services.expedition_member_service import ExpeditionMemberService
from app.services.notification_service import (
    NotificationService,
    get_notification_service,
)


router = APIRouter(prefix="/expedition_members", tags=["expedition members"])


@router.get("/", response_model=list[ExpeditionMemberRead])
async def get_expedition_members(
    member_user: MemberUser,
    expedition_member_service: Annotated[ExpeditionMemberService, Depends()],
):
    return await expedition_member_service.fetch_all(member_user)


@router.patch(
    "/{expedition_member_id}/",
    response_model=ExpeditionMemberDetails,
)
async def update_expedition_member(
    members_invitation: MembersInvitation,
    expedition_member_data: ExpeditionMemberPartial,
    expedition_member_service: Annotated[ExpeditionMemberService, Depends()],
    background_tasks: BackgroundTasks,
    notification_service: NotificationService = Depends(
        get_notification_service
    ),
):
    if expedition_member_data.state:
        await expedition_member_service.update_status(
            members_invitation,
            expedition_member_data.state,
        )

        background_tasks.add_task(
            notification_service.notify_member_confirmed,
            expedition_id=members_invitation.expedition_id,
            member_who_confirmed_id=members_invitation.user_id,
        )
    else:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Other fields cannot be updated",
        )

    return members_invitation
