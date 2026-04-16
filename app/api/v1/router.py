from fastapi import APIRouter

from app.api.v1 import auth
from app.api.v1 import expedition

router = APIRouter(prefix="/v1")

router.include_router(auth.router)
router.include_router(expedition.router)
