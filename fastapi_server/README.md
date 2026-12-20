# ParkKeys FastAPI Backend (IT 110 Activity 10)

FastAPI + PostgreSQL backend for ParkKeys: queue management and demand prediction for community transportation.
It reuses the PostgreSQL schema from IT 108 (`sql/schema.sql`).

## Run it (Windows, PowerShell, inside this folder)

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

1. In pgAdmin create a **test** database named `parkkeys_api_test` (keep Auto commit ON).
2. Open a Query Tool on it, load `sql/schema.sql`, press F5.
3. Copy `.env.example` to `.env` and fill in your own values (database password, a long random `SECRET_KEY`, admin email and password). **Never commit `.env`.**
4. Create the first admin:  `python -m scripts.create_admin`
5. Start the server:

```
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Health check: http://127.0.0.1:8000/health  ->  `{"status": "ok"}`
Swagger UI:   http://127.0.0.1:8000/docs

## Test procedure (Swagger UI)

1. `POST /auth/register` three times: a user (Ana), a user (Ben), a driver (Dino, with plate_number).
2. `POST /auth/login` as admin -> copy `access_token` -> click **Authorize** -> paste the token (without the word Bearer) -> Authorize.
3. Follow the order in the table below. To switch role, log in again and Authorize with the new token.

| # | Role | Operation | Sample body | Expected |
|---|------|-----------|-------------|----------|
| 1 | none | GET /health | | 200 |
| 2 | none | POST /auth/register | `{"full_name":"Ana Civilian","email":"ana@example.com","password":"Ana#12345"}` | 201 |
| 3 | none | POST /auth/register (driver) | `{"full_name":"Dino Driver","email":"dino@example.com","password":"Dino#12345","role":"driver","plate_number":"ABC-1234","vehicle_type":"van"}` | 201 |
| 4 | none | POST /auth/login | `{"email":"ana@example.com","password":"Ana#12345"}` | 200 |
| 5 | any | GET /me | | 200 |
| 6 | any | PATCH /me | `{"full_name":"Ana Santos"}` | 200 |
| 7 | admin | GET /admin/overview | | 200 |
| 8 | admin | GET /admin/drivers | | 200 |
| 9 | admin | POST /admin/drivers/1/approve | | 200 |
| 10 | driver | POST /driver/queue/join | `{"terminal_id":1}` | 201 |
| 11 | driver | GET /driver/status | | 200 |
| 12 | any | GET /terminals/1/queue | | 200 |
| 13 | user | POST /ride-requests | `{"terminal_id":1}` | 201 |
| 14 | user | GET /ride-requests | | 200 |
| 15 | admin | POST /admin/ride-requests/1/dispatch | | 200 |
| 16 | user | PATCH /ride-requests/{id}/cancel | (a still-pending request) | 200 |
| 17 | admin | POST /admin/predictions | `{"terminal_id":1,"predicted_for":"2026-12-20T08:00:00+08:00","predicted_demand":14,"model_version":"v1"}` | 201 |
| 18 | any | GET /predictions/1 | | 200 |
| 19 | admin | DELETE /admin/predictions/1 | | 200 |
| 20 | driver | POST /driver/queue/leave | (after joining again) | 200 |
| 21 | admin | POST /admin/drivers/1/suspend | | 200 |

Expected negative tests (not defects): no token -> 401, wrong password -> 401, user opens `/admin/...` -> 403,
duplicate email -> 409, bad input -> 422, dispatching the same driver twice -> 409.

## Automated tests

```
python -m pytest -v
```

The tests run against the **test** database and empty its tables first. They refuse to run if the database name does not contain "test".
