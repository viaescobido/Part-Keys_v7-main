from fastapi import APIRouter, Depends, HTTPException

from app.db import transaction
from app.schemas import PredictionIn
from app.security import require_role

router = APIRouter(prefix="/admin", tags=["Admin"], dependencies=[Depends(require_role("admin"))])


@router.get("/overview", summary="Counts for the admin dashboard")
def overview():
    with transaction() as cur:
        cur.execute("""SELECT
            (SELECT count(*) FROM users WHERE role = 'user')                  AS civilians,
            (SELECT count(*) FROM drivers WHERE is_active)                     AS active_drivers,
            (SELECT count(*) FROM drivers WHERE NOT is_active)                 AS pending_or_suspended_drivers,
            (SELECT count(*) FROM queue_entries WHERE status = 'WAITING')      AS drivers_waiting,
            (SELECT count(*) FROM ride_requests WHERE status = 'PENDING')      AS pending_requests,
            (SELECT count(*) FROM ride_requests WHERE status = 'ASSIGNED')     AS assigned_requests""")
        return cur.fetchone()


@router.get("/drivers", summary="List all drivers")
def list_drivers():
    with transaction() as cur:
        cur.execute("SELECT d.driver_id, u.full_name, u.email, d.plate_number, d.vehicle_type, d.is_active "
                    "FROM drivers d JOIN users u ON u.user_id = d.user_id ORDER BY d.driver_id")
        return cur.fetchall()


def _set_active(driver_id: int, active: bool):
    with transaction() as cur:
        cur.execute("UPDATE drivers SET is_active = %s WHERE driver_id = %s RETURNING driver_id, plate_number, is_active",
                    (active, driver_id))
        row = cur.fetchone()
        if row is None:
            raise HTTPException(404, "Driver not found.")
        if not active:  # a suspended driver leaves the queue
            cur.execute("UPDATE queue_entries SET status = 'CANCELLED' WHERE driver_id = %s AND status = 'WAITING'", (driver_id,))
        return row


@router.post("/drivers/{driver_id}/approve", summary="Approve a driver")
def approve_driver(driver_id: int):
    return _set_active(driver_id, True)


@router.post("/drivers/{driver_id}/suspend", summary="Suspend a driver")
def suspend_driver(driver_id: int):
    return _set_active(driver_id, False)


@router.post("/ride-requests/{request_id}/dispatch", summary="Assign the front-of-queue driver to a request")
def dispatch(request_id: int):
    """One transaction with two conditional UPDATEs (the IT 108 Section 12 design):
    0 rows from either UPDATE means someone else got there first, so ROLLBACK and return 409."""
    with transaction() as cur:
        cur.execute("SELECT terminal_id FROM ride_requests WHERE request_id = %s AND status = 'PENDING'", (request_id,))
        req = cur.fetchone()
        if req is None:
            raise HTTPException(404, "Request not found or no longer pending.")
        cur.execute("SELECT queue_id FROM queue_entries WHERE terminal_id = %s AND status = 'WAITING' "
                    "ORDER BY queue_position LIMIT 1", (req["terminal_id"],))
        front = cur.fetchone()
        if front is None:
            raise HTTPException(409, "No driver is waiting at that terminal.")
        cur.execute("UPDATE queue_entries SET status = 'DISPATCHED' WHERE queue_id = %s AND status = 'WAITING' "
                    "RETURNING queue_id, status", (front["queue_id"],))
        if cur.fetchone() is None:
            raise HTTPException(409, "That driver was just dispatched to another request.")
        cur.execute("UPDATE ride_requests SET status = 'ASSIGNED', queue_id = %s "
                    "WHERE request_id = %s AND status = 'PENDING' RETURNING request_id, status, queue_id",
                    (front["queue_id"], request_id))
        row = cur.fetchone()
        if row is None:
            raise HTTPException(409, "That request is no longer pending.")
        return row


@router.post("/predictions", status_code=201, summary="Store an ML demand prediction")
def add_prediction(body: PredictionIn):
    with transaction() as cur:
        cur.execute("INSERT INTO demand_predictions (terminal_id, predicted_for, predicted_demand, model_version) "
                    "VALUES (%s, %s, %s, %s) RETURNING *",
                    (body.terminal_id, body.predicted_for, body.predicted_demand, body.model_version))
        return cur.fetchone()


@router.delete("/predictions/{prediction_id}", summary="Delete an old prediction")
def delete_prediction(prediction_id: int):
    with transaction() as cur:
        cur.execute("DELETE FROM demand_predictions WHERE prediction_id = %s RETURNING prediction_id", (prediction_id,))
        if cur.fetchone() is None:
            raise HTTPException(404, "Prediction not found.")
    return {"deleted": prediction_id}
