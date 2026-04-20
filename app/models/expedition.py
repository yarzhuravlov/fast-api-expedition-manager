import datetime
import enum
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, DateTime, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.mixins import TimestampMixin

if TYPE_CHECKING:
    from app.models.user import User
    from app.models.expedition_member import ExpeditionMember


class ExpeditionStatus(enum.Enum):
    DRAFT = "draft"
    READY = "ready"
    ACTIVE = "active"
    FINISHED = "finished"


class Expedition(TimestampMixin, Base):
    __tablename__ = "expeditions"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str]
    description: Mapped[str] = mapped_column(nullable=True)
    status: Mapped[ExpeditionStatus] = mapped_column(
        default=ExpeditionStatus.DRAFT
    )

    start_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True)
    )
    end_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    capacity: Mapped[int] = mapped_column(
        CheckConstraint("capacity >= 1"), nullable=False
    )

    chief_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    chief: Mapped["User"] = relationship(
        back_populates="expeditions_as_a_chief"
    )

    member_records: Mapped[list["ExpeditionMember"]] = relationship(
        back_populates="expedition"
    )

    expeditions_as_a_member: Mapped[list["User"]] = relationship(
        secondary="expedition_members",
        back_populates="expeditions",
        viewonly=True,
    )
