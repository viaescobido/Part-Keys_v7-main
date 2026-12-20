from fastapi import APIRouter, HTTPException
from psycopg2 import errors

from app.db import transaction
from app.schemas import LoginIn, RegisterIn
from app.security import create_token, hash_password, verify_password

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", status_code=201, summary="Register a civilian user or a driver")
def register(body: RegisterIn):
    try:
        with transaction() as cur:
            cur.execute(
                "INSERT INTO users (full_name, email, password_hash, role) VALUES (%s, %s, %s, %s) RETURNING user_id",
                (body.full_name, body.email.lower(), hash_password(body.password), body.role),
            )
            user_id = cur.fetchone()["user_id"]
            driver_id = None
            if body.role == "driver":
                cur.execute(
                    "INSERT INTO drivers (user_id, plate_number, vehicle_type) VALUES (%s, %s, %s) RETURNING driver_id",
                    (user_id, body.plate_number, body.vehicle_type),
                )
                driver_id = cur.fetchone()["driver_id"]
    except errors.UniqueViolation:
        raise HTTPException(409, "That email or plate number is already registered.")
    return {"user_id": user_id, "driver_id": driver_id, "role": body.role,
            "message": "Registered." if body.role == "user" else "Registered. Wait for admin approval before joining a queue."}


@router.post("/login", summary="Log in and get an access token")
def login(body: LoginIn):
    with transaction() as cur:
        cur.execute("SELECT user_id, password_hash, role FROM users WHERE email = %s", (body.email.lower(),))
        user = cur.fetchone()
    # one message for a wrong email and a wrong password
    if user is None or not verify_password(body.password, user["password_hash"]):
        raise HTTPException(401, "Wrong email or password.")
    return {"access_token": create_token(user["user_id"], user["role"]), "token_type": "bearer",
            "user_id": user["user_id"], "role": user["role"]}
