from fastapi import APIRouter

from app.api.v1 import auth
from app.api.v1 import expedition
from app.api.v1 import expedition_member
from app.api.v1 import ws

router = APIRouter(prefix="/v1")

router.include_router(auth.router)
router.include_router(expedition.router)
router.include_router(expedition_member.router)
router.include_router(ws.router)
