from pydantic import BaseModel, ConfigDict


class UserRead(BaseModel):
    email: str
    name: str

    model_config = ConfigDict(from_attributes=True)
