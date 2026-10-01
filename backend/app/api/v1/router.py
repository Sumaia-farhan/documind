from fastapi import APIRouter, Request

from app.modules.auth.router import router as auth_router
from app.modules.folders.router import router as folders_router
from app.modules.users.router import router as users_router
from app.modules.workspaces.router import router as workspaces_router
from app.shared.responses import envelope

api_router = APIRouter()


@api_router.get("/health", tags=["health"])
def health(request: Request):
    return envelope(request, {"status": "ok"})


api_router.include_router(auth_router)
api_router.include_router(users_router)
api_router.include_router(workspaces_router)
api_router.include_router(folders_router)
