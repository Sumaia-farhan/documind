from fastapi import APIRouter, Depends, Request
from pymongo.database import Database

from app.core.dependencies import get_current_user
from app.database.connection import get_db
from app.modules.auth.service import public_user
from app.modules.users.schemas import UserUpdate
from app.modules.workspaces.service import list_for_user
from app.shared.responses import envelope
from app.shared.utils import utcnow

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me")
def me(request: Request, user: dict = Depends(get_current_user), db: Database = Depends(get_db)):
    return envelope(request, {**public_user(user), "workspaces": list_for_user(db, user["_id"])})


@router.patch("/me")
def update_me(
    body: UserUpdate,
    request: Request,
    user: dict = Depends(get_current_user),
    db: Database = Depends(get_db),
):
    name = body.fullName.strip()
    db.users.update_one({"_id": user["_id"]}, {"$set": {"fullName": name, "updatedAt": utcnow()}})
    return envelope(request, public_user({**user, "fullName": name}))
