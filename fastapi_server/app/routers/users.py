from fastapi import APIRouter, Depends

from app.db import transaction
from app.schemas import ProfileIn
from app.security import current_user

router = APIRouter(tags=["Profile"])


@router.get("/me", summary="Show my profile")
def get_me(user: dict = Depends(current_user)):
    return user


@router.patch("/me", summary="Change my full name")
def update_me(body: ProfileIn, user: dict = Depends(current_user)):
    with transaction() as cur:
        cur.execute("UPDATE users SET full_name = %s WHERE user_id = %s RETURNING user_id, full_name, email, role",
                    (body.full_name, user["user_id"]))
        return cur.fetchone()
