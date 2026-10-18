from fastapi import APIRouter, Request

from app.modules.artifacts.router import router as artifacts_router
from app.modules.assistant.router import router as assistant_router
from app.modules.auth.router import router as auth_router
from app.modules.collections.router import router as collections_router
from app.modules.conversations.router import router as conversations_router
from app.modules.dashboard.router import router as dashboard_router
from app.modules.documents.router import router as documents_router
from app.modules.folders.router import router as folders_router
from app.modules.jobs.router import router as jobs_router
from app.modules.search.router import router as search_router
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
api_router.include_router(collections_router)
api_router.include_router(documents_router)
api_router.include_router(dashboard_router)
api_router.include_router(jobs_router)
api_router.include_router(search_router)
api_router.include_router(conversations_router)
api_router.include_router(assistant_router)
api_router.include_router(artifacts_router)
