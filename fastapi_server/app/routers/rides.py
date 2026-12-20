from fastapi import APIRouter, Depends, HTTPException

from app.db import transaction
from app.schemas import RideRequestIn
from app.security import current_user, require_role

router = APIRouter(tags=["Ride requests"])


@router.post("/ride-requests", status_code=201, summary="Civilian asks for a ride at a terminal")
def create_request(body: RideRequestIn, user: dict = Depends(require_role("user"))):
    with transaction() as cur:
        cur.execute("INSERT INTO ride_requests (user_id, terminal_id) VALUES (%s, %s) "
                    "RETURNING request_id, user_id, terminal_id, status, requested_at", (user["user_id"], body.terminal_id))
        return cur.fetchone()


@router.get("/ride-requests", summary="List my ride requests (admin sees all)")
def list_requests(user: dict = Depends(current_user)):
    with transaction() as cur:
        if user["role"] == "admin":
            cur.execute("SELECT * FROM ride_requests ORDER BY request_id")
        elif user["role"] == "user":
            cur.execute("SELECT * FROM ride_requests WHERE user_id = %s ORDER BY request_id", (user["user_id"],))
        else:  # driver: only requests assigned to this driver's queue entries
            cur.execute("SELECT r.* FROM ride_requests r JOIN queue_entries q ON q.queue_id = r.queue_id "
                        "JOIN drivers d ON d.driver_id = q.driver_id WHERE d.user_id = %s ORDER BY r.request_id",
                        (user["user_id"],))
        return cur.fetchall()


@router.patch("/ride-requests/{request_id}/cancel", summary="Cancel my pending request")
def cancel_request(request_id: int, user: dict = Depends(require_role("user"))):
    with transaction() as cur:
        cur.execute("UPDATE ride_requests SET status = 'CANCELLED' "
                    "WHERE request_id = %s AND user_id = %s AND status = 'PENDING' RETURNING request_id, status",
                    (request_id, user["user_id"]))
        row = cur.fetchone()
        if row is None:
            raise HTTPException(409, "Request not found, not yours, or no longer pending.")
        return row
