"""Runs every endpoint once with valid data, in order, then a few expected negative tests.
Run:  python -m pytest -v"""
import os

import pytest

S = {}  # shared state between the ordered tests


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def login(client, email, password):
    r = client.post("/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


# ---- health -------------------------------------------------------------
def test_01_health(client):
    r = client.get("/health")
    assert r.status_code == 200 and r.json() == {"status": "ok"}


# ---- authentication -----------------------------------------------------
def test_02_register_user_ana(client):
    r = client.post("/auth/register", json={"full_name": "Ana Civilian", "email": "ana@example.com", "password": "Ana#12345"})
    assert r.status_code == 201 and r.json()["role"] == "user"


def test_03_register_user_ben(client):
    r = client.post("/auth/register", json={"full_name": "Ben Civilian", "email": "ben@example.com", "password": "Ben#12345"})
    assert r.status_code == 201


def test_04_register_driver(client):
    r = client.post("/auth/register", json={"full_name": "Dino Driver", "email": "dino@example.com", "password": "Dino#12345",
                                            "role": "driver", "plate_number": "ABC-1234", "vehicle_type": "van"})
    assert r.status_code == 201 and r.json()["driver_id"] == 1
    S["driver_id"] = r.json()["driver_id"]


def test_05_login_admin(client):
    S["admin"] = login(client, os.environ["ADMIN_EMAIL"], os.environ["ADMIN_PASSWORD"])


def test_06_login_users(client):
    S["ana"] = login(client, "ana@example.com", "Ana#12345")
    S["ben"] = login(client, "ben@example.com", "Ben#12345")
    S["dino"] = login(client, "dino@example.com", "Dino#12345")


# ---- profile ------------------------------------------------------------
def test_07_get_me(client):
    r = client.get("/me", headers=auth(S["ana"]))
    assert r.status_code == 200 and r.json()["email"] == "ana@example.com"


def test_08_update_me(client):
    r = client.patch("/me", headers=auth(S["ana"]), json={"full_name": "Ana Santos"})
    assert r.status_code == 200 and r.json()["full_name"] == "Ana Santos"


# ---- admin: drivers -----------------------------------------------------
def test_09_admin_overview(client):
    r = client.get("/admin/overview", headers=auth(S["admin"]))
    assert r.status_code == 200 and r.json()["civilians"] == 2


def test_10_admin_list_drivers(client):
    r = client.get("/admin/drivers", headers=auth(S["admin"]))
    assert r.status_code == 200 and r.json()[0]["is_active"] is False


def test_11_driver_cannot_join_before_approval(client):  # expected negative test
    r = client.post("/driver/queue/join", headers=auth(S["dino"]), json={"terminal_id": 1})
    assert r.status_code == 403


def test_12_admin_approve_driver(client):
    r = client.post(f"/admin/drivers/{S['driver_id']}/approve", headers=auth(S["admin"]))
    assert r.status_code == 200 and r.json()["is_active"] is True


# ---- driver queue -------------------------------------------------------
def test_13_driver_join_queue(client):
    r = client.post("/driver/queue/join", headers=auth(S["dino"]), json={"terminal_id": 1})
    assert r.status_code == 201 and r.json()["queue_position"] == 1 and r.json()["status"] == "WAITING"
    S["queue_id"] = r.json()["queue_id"]


def test_14_driver_status(client):
    r = client.get("/driver/status", headers=auth(S["dino"]))
    assert r.status_code == 200 and r.json()["queue_entry"]["queue_id"] == S["queue_id"]


def test_15_terminal_queue(client):
    r = client.get("/terminals/1/queue", headers=auth(S["ana"]))
    assert r.status_code == 200 and r.json()["waiting"] == 1


# ---- ride requests and dispatch ----------------------------------------
def test_16_create_request_ana(client):
    r = client.post("/ride-requests", headers=auth(S["ana"]), json={"terminal_id": 1})
    assert r.status_code == 201 and r.json()["status"] == "PENDING"
    S["req_ana"] = r.json()["request_id"]


def test_17_create_request_ben(client):
    r = client.post("/ride-requests", headers=auth(S["ben"]), json={"terminal_id": 1})
    assert r.status_code == 201
    S["req_ben"] = r.json()["request_id"]


def test_18_list_my_requests(client):
    r = client.get("/ride-requests", headers=auth(S["ana"]))
    assert r.status_code == 200 and len(r.json()) == 1


def test_19_admin_dispatch(client):
    r = client.post(f"/admin/ride-requests/{S['req_ana']}/dispatch", headers=auth(S["admin"]))
    assert r.status_code == 200 and r.json()["status"] == "ASSIGNED" and r.json()["queue_id"] == S["queue_id"]


def test_20_second_dispatch_conflict(client):  # IT 108 Section 12: the same driver cannot be assigned twice
    r = client.post(f"/admin/ride-requests/{S['req_ben']}/dispatch", headers=auth(S["admin"]))
    assert r.status_code == 409


def test_21_driver_sees_assigned_request(client):
    r = client.get("/ride-requests", headers=auth(S["dino"]))
    assert r.status_code == 200 and r.json()[0]["request_id"] == S["req_ana"]


def test_22_cancel_request(client):
    r = client.patch(f"/ride-requests/{S['req_ben']}/cancel", headers=auth(S["ben"]))
    assert r.status_code == 200 and r.json()["status"] == "CANCELLED"


# ---- predictions --------------------------------------------------------
def test_23_admin_add_prediction(client):
    r = client.post("/admin/predictions", headers=auth(S["admin"]),
                    json={"terminal_id": 1, "predicted_for": "2026-12-20T08:00:00+08:00",
                          "predicted_demand": 14, "model_version": "v1"})
    assert r.status_code == 201
    S["pred_id"] = r.json()["prediction_id"]


def test_24_get_predictions(client):
    r = client.get("/predictions/1", headers=auth(S["dino"]))
    assert r.status_code == 200 and r.json()[0]["predicted_demand"] == 14


def test_25_delete_prediction(client):
    r = client.delete(f"/admin/predictions/{S['pred_id']}", headers=auth(S["admin"]))
    assert r.status_code == 200 and r.json() == {"deleted": S["pred_id"]}


# ---- leave queue / suspend ---------------------------------------------
def test_26_driver_leave_and_rejoin(client):
    # Dino was DISPATCHED, so nothing is waiting: leaving gives 404 (expected negative test)
    assert client.post("/driver/queue/leave", headers=auth(S["dino"])).status_code == 404
    r = client.post("/driver/queue/join", headers=auth(S["dino"]), json={"terminal_id": 1})
    assert r.status_code == 201
    r = client.post("/driver/queue/leave", headers=auth(S["dino"]))
    assert r.status_code == 200 and r.json()["status"] == "CANCELLED"


def test_27_admin_suspend_driver(client):
    r = client.post(f"/admin/drivers/{S['driver_id']}/suspend", headers=auth(S["admin"]))
    assert r.status_code == 200 and r.json()["is_active"] is False


# ---- expected negative tests (error handling works) ---------------------
def test_28_no_token_401(client):
    assert client.get("/me").status_code == 401


def test_29_wrong_password_401(client):
    r = client.post("/auth/login", json={"email": "ana@example.com", "password": "wrong-password"})
    assert r.status_code == 401 and r.json()["detail"] == "Wrong email or password."


def test_30_user_cannot_open_admin_403(client):
    assert client.get("/admin/overview", headers=auth(S["ana"])).status_code == 403


def test_31_duplicate_email_409(client):
    r = client.post("/auth/register", json={"full_name": "Ana Again", "email": "ana@example.com", "password": "Ana#12345"})
    assert r.status_code == 409


def test_32_bad_input_422(client):
    r = client.post("/auth/register", json={"full_name": "A", "email": "not-an-email", "password": "short"})
    assert r.status_code == 422
