import enum
from typing import TYPE_CHECKING

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.mixins import TimestampMixin
from app.models.base import Base

if TYPE_CHECKING:
    from app.models.expedition import Expedition
    from app.models.expedition_member import ExpeditionMember


class UserRole(enum.Enum):
    CHIEF = "chief"
    MEMBER = "member"


class User(TimestampMixin, Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    role: Mapped[UserRole] = mapped_column()

    hashed_password: Mapped[str] = mapped_column(nullable=True)

    expeditions_as_a_chief: Mapped[list["Expedition"]] = relationship(
        back_populates="chief"
    )
    member_records: Mapped[list["ExpeditionMember"]] = relationship(
        back_populates="user"
    )
    expeditions_as_a_member: Mapped[list["Expedition"]] = relationship(
        secondary="expedition_members",
        back_populates="members",
        viewonly=True,
    )
