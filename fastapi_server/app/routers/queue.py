from fastapi import APIRouter, Depends, HTTPException
from psycopg2 import errors

from app.db import transaction
from app.schemas import QueueJoinIn
from app.security import current_user, require_role

router = APIRouter(tags=["Queue and demand"])


@router.get("/terminals/{terminal_id}/queue", summary="Drivers waiting at a terminal, in order")
def terminal_queue(terminal_id: int, user: dict = Depends(current_user)):
    with transaction() as cur:
        cur.execute("SELECT q.queue_id, q.queue_position, d.plate_number, d.vehicle_type, q.joined_at "
                    "FROM queue_entries q JOIN drivers d ON d.driver_id = q.driver_id "
                    "WHERE q.terminal_id = %s AND q.status = 'WAITING' ORDER BY q.queue_position", (terminal_id,))
        rows = cur.fetchall()
    return {"terminal_id": terminal_id, "waiting": len(rows), "queue": rows}


@router.get("/predictions/{terminal_id}", summary="Latest demand predictions for a terminal")
def predictions(terminal_id: int, user: dict = Depends(current_user)):
    with transaction() as cur:
        cur.execute("SELECT * FROM demand_predictions WHERE terminal_id = %s ORDER BY predicted_for DESC LIMIT 10",
                    (terminal_id,))
        return cur.fetchall()


@router.get("/driver/status", summary="My driver profile and queue position")
def driver_status(user: dict = Depends(require_role("driver"))):
    with transaction() as cur:
        cur.execute("SELECT driver_id, plate_number, vehicle_type, is_active FROM drivers WHERE user_id = %s",
                    (user["user_id"],))
        driver = cur.fetchone()
        cur.execute("SELECT queue_id, terminal_id, queue_position, status FROM queue_entries "
                    "WHERE driver_id = %s AND status = 'WAITING'", (driver["driver_id"],))
        entry = cur.fetchone()
    return {"driver": driver, "queue_entry": entry}


@router.post("/driver/queue/join", status_code=201, summary="Join the queue at a terminal")
def join_queue(body: QueueJoinIn, user: dict = Depends(require_role("driver"))):
    try:
        with transaction() as cur:
            cur.execute("SELECT driver_id, is_active FROM drivers WHERE user_id = %s", (user["user_id"],))
            driver = cur.fetchone()
            if not driver["is_active"]:
                raise HTTPException(403, "Your driver account is not approved (or is suspended).")
            cur.execute("SELECT COALESCE(MAX(queue_position), 0) + 1 AS pos FROM queue_entries "
                        "WHERE terminal_id = %s AND status = 'WAITING'", (body.terminal_id,))
            pos = cur.fetchone()["pos"]
            cur.execute("INSERT INTO queue_entries (terminal_id, driver_id, queue_position) VALUES (%s, %s, %s) "
                        "RETURNING queue_id, terminal_id, queue_position, status", (body.terminal_id, driver["driver_id"], pos))
            return cur.fetchone()
    except errors.UniqueViolation:
        raise HTTPException(409, "You are already waiting in a queue.")


@router.post("/driver/queue/leave", summary="Leave the queue")
def leave_queue(user: dict = Depends(require_role("driver"))):
    with transaction() as cur:
        cur.execute("UPDATE queue_entries SET status = 'CANCELLED' WHERE status = 'WAITING' AND driver_id = "
                    "(SELECT driver_id FROM drivers WHERE user_id = %s) RETURNING queue_id, status", (user["user_id"],))
        row = cur.fetchone()
        if row is None:
            raise HTTPException(404, "You are not waiting in any queue.")
        return row
