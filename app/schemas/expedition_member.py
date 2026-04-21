from datetime import datetime

from pydantic import BaseModel, EmailStr

from app.models.expedition_member import InvitationState
from app.schemas.expedition import ExpeditionRead


class CreateExpeditionMember(BaseModel):
    member_email: EmailStr


class ExpeditionMemberBase(BaseModel):
    user_id: int


class ExpeditionMemberRead(ExpeditionMemberBase):
    id: int
    expedition_id: int
    state: InvitationState
    invited_at: datetime


class ExpeditionMemberDetails(ExpeditionMemberRead):
    expedition: ExpeditionRead


class ExpeditionMemberPartial(BaseModel):
    state: InvitationState | None = None
