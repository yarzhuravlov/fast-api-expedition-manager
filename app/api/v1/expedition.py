from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status

from app.api.v1.deps import ChiefsExpedition, ChiefUser, CurrentUser
from app.models.user import UserRole
from app.schemas.expedition import (
    ExpeditionBase,
    ExpeditionDetails,
    ExpeditionPartial,
    ExpeditionRead,
)
from app.schemas.expedition_member import (
    CreateExpeditionMember,
    ExpeditionMemberDetails,
)
from app.services.expedition_member_service import ExpeditionMemberService
from app.services.expedition_service import ExpeditionService
from app.services.notification_service import (
    NotificationService,
    get_notification_service,
)
from app.services.user_service import UserService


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


@router.get("/", response_model=list[ExpeditionRead])
async def get_expeditions(
    current_user: CurrentUser,
    expedition_service: Annotated[ExpeditionService, Depends()],
):
    return await expedition_service.fetch_all(current_user)


@router.post(
    "/{expedition_id}/expedition_members/",
    response_model=ExpeditionMemberDetails,
    status_code=status.HTTP_201_CREATED,
)
async def add_expedition_member(
    expedition: ChiefsExpedition,
    expedition_member_data: CreateExpeditionMember,
    expedition_member_service: Annotated[ExpeditionMemberService, Depends()],
    users_service: Annotated[UserService, Depends()],
    background_tasks: BackgroundTasks,
    notifications: NotificationService = Depends(get_notification_service),
):
    new_expedition_member = await users_service.get_by_email(
        expedition_member_data.member_email
    )

    if new_expedition_member is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=(
                f"Member with email '{expedition_member_data.member_email}' "
                "not found"
            ),
        )

    if new_expedition_member.role != UserRole.MEMBER:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only users with member role can be expedition members",
        )

    expedition_member = await expedition_member_service.create(
        expedition=expedition,
        user=new_expedition_member,
    )

    background_tasks.add_task(
        notifications.notify_new_invitation,
        expedition_id=expedition.id,
    )

    return expedition_member


@router.patch(
    "/{expedition_id}/",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def update_expedition(
    expedition: ChiefsExpedition,
    expedition_data: ExpeditionPartial,
    expedition_service: Annotated[ExpeditionService, Depends()],
    background_tasks: BackgroundTasks,
    notification_service: NotificationService = Depends(
        get_notification_service
    ),
):
    if expedition_data.status:
        await expedition_service.update_expedition_status(
            expedition=expedition, new_status=expedition_data.status
        )

        background_tasks.add_task(
            notification_service.notify_expedition_status_changed,
            expedition_id=expedition.id,
        )

    else:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only status field can be updated",
        )
