from fastapi import APIRouter, HTTPException
from bson import ObjectId

from app.db.connection import users_col
from app.models.schemas import LoginRequest

router = APIRouter(tags=["auth"])


@router.get("/users")
async def list_users():
    users = await users_col.find().to_list(length=1000)
    return [{"id": str(u["_id"]), "name": u["name"], "email": u["email"]} for u in users]


@router.post("/auth/login")
async def login(payload: LoginRequest):
    user = await users_col.find_one({"_id": ObjectId(payload.user_id)})
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return {"id": str(user["_id"]), "name": user["name"], "email": user["email"]}
