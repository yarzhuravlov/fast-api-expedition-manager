from typing import Annotated

from fastapi import Depends, HTTPException, status

from app.core.security import (
    create_access_token,
    decode_token,
    verify_password,
)
from app.models.user import User
from app.repos.user_repository import UserRepository


class AuthService:
    def __init__(
        self,
        user_repo: Annotated[UserRepository, Depends()],
    ) -> None:
        self.user_repo = user_repo

    async def login(self, email: str, password: str) -> str:
        user = await self.user_repo.get_by_email(email)
        if not user or not verify_password(password, user.hashed_password):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid credentials",
            )

        return create_access_token(user.id)

    async def get_current_user(self, token: str) -> User:
        try:
            user_id = int(decode_token(token))
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token",
                headers={"WWW-Authenticate": "Bearer"},
            )

        user = await self.user_repo.get_by_id(user_id)

        if not user:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)

        return user
