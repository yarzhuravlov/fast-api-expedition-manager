from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer

from app.models.expedition import Expedition
from app.models.user import User, UserRole
from app.services.auth_service import AuthService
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
