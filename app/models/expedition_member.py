import datetime
import enum
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.user import User
    from app.models.expedition import Expedition


class InvitationState(enum.Enum):
    INVITED = "invited"
    CONFIRMED = "confirmed"


class ExpeditionMember(Base):
    __tablename__ = "expedition_members"

    id: Mapped[int] = mapped_column(primary_key=True)

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    user: Mapped["User"] = relationship(back_populates="member_records")

    expedition_id: Mapped[int] = mapped_column(ForeignKey("expeditions.id"))
    expedition: Mapped["Expedition"] = relationship(
        back_populates="member_records",
    )

    state: Mapped[InvitationState] = mapped_column(
        default=InvitationState.INVITED,
    )
    invited_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
    )
    confirmed_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    __table_args__ = (
        UniqueConstraint(
            "user_id", "expedition_id", name="uq_user_expedition"
        ),
    )
