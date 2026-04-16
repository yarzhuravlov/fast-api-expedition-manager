from typing import Annotated

from fastapi import Depends
from fastapi.security import OAuth2PasswordBearer

from app.models.user import User
from app.services.auth_service import AuthService


oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/v1/auth/login")


async def get_current_user(
    token: Annotated[str, Depends(oauth2_scheme)],
    auth_service: Annotated[AuthService, Depends()],
) -> User:
    return await auth_service.get_current_user(token)


CurrentUser = Annotated[User, Depends(get_current_user)]
