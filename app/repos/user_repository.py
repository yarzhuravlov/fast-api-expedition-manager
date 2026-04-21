from sqlalchemy import select

from app.models.user import User, UserRole
from app.repos.base import BaseRepository


class UserRepository(BaseRepository):
    async def create(
        self,
        *,
        email: str,
        name: str,
        role: UserRole,
        hashed_password: str,
    ):
        user = User(
            email=email,
            name=name,
            role=role,
            hashed_password=hashed_password,
        )

        self.db.add(user)
        await self.db.flush()

        return user

    async def get_by_email(self, email: str) -> User | None:
        result = await self.db.execute(select(User).where(User.email == email))
        return result.scalar_one_or_none()

    async def get_by_id(self, id: int) -> User | None:
        result = await self.db.execute(select(User).where(User.id == id))
        return result.scalar_one_or_none()

    async def lock_for_update(self, user_ids: list[int]) -> None:
        await self.db.execute(
            select(User)
            .where(User.id.in_(user_ids))
            .with_for_update()
            .order_by(User.id)
        )
