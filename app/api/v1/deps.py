from http.client import HTTP_PORT
import re
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer

from app.models.expedition import Expedition
from app.models.expedition_member import ExpeditionMember
from app.models.user import User, UserRole
from app.services.auth_service import AuthService
from app.services.expedition_member_service import ExpeditionMemberService
from app.services.expedition_service import ExpeditionService


oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/v1/auth/login")


async def get_current_user(
    token: Annotated[str, Depends(oauth2_scheme)],
    auth_service: Annotated[AuthService, Depends()],
) -> User:
    return await auth_service.get_current_user(token)


CurrentUser = Annotated[User, Depends(get_current_user)]


async def only_chiefs(current_user: CurrentUser) -> User:
    if current_user.role != UserRole.CHIEF:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User should be chief",
        )
    return current_user


ChiefUser = Annotated[User, Depends(only_chiefs)]


async def only_members(current_user: CurrentUser) -> User:
    if current_user.role != UserRole.MEMBER:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User should be member",
        )

    return current_user


MemberUser = Annotated[User, Depends(only_members)]


async def chiefs_expedition(
    expedition_id: int,
    chief: ChiefUser,
    expedition_service: Annotated[ExpeditionService, Depends()],
) -> Expedition:
    expedition = await expedition_service.get_chiefs_expedition(
        expedition_id, chief
    )

    if expedition is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Expedition not found",
        )

    return expedition


ChiefsExpedition = Annotated[Expedition, Depends(chiefs_expedition)]


async def members_invitation(
    expedition_member_id: int,
    member: MemberUser,
    expedition_member_service: Annotated[ExpeditionMemberService, Depends()],
) -> ExpeditionMember:
    expedition_members = await expedition_member_service.get(
        id=expedition_member_id,
        user=member,
    )

    if not expedition_members:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Expedition Member record not found",
        )

    if len(expedition_members) > 1:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Something went wrong",
        )

    return expedition_members[0]


MembersInvitation = Annotated[ExpeditionMember, Depends(members_invitation)]
