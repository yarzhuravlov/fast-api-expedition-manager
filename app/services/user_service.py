from typing import Annotated

from fastapi import Depends

from app.core.security import hash_password
from app.models.user import User, UserRole
from app.repos.user_repository import UserRepository


class UserService:
    def __init__(
        self,
        user_repo: Annotated[UserRepository, Depends()],
    ) -> None:
        self.user_repo = user_repo

    async def create(
        self,
        *,
        email: str,
        name: str,
        role: UserRole,
        password: str,
    ) -> User:
        user = await self.user_repo.create(
            email=email,
            name=name,
            role=role,
            hashed_password=hash_password(password),
        )

        await self.user_repo.db.commit()

        return user

    async def get_by_email(self, email: str):
        return await self.user_repo.get_by_email(email)
