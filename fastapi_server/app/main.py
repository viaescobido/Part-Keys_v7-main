import logging

import psycopg2
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.routers import admin, auth, queue, rides, users

log = logging.getLogger("parkkeys")

app = FastAPI(title="ParkKeys API", version="1.0.0",
              description="Queue management and demand prediction for community transportation.")


@app.exception_handler(psycopg2.Error)
async def database_error(request: Request, exc: psycopg2.Error):
    log.exception("database error")  # details go to the log, never to the user
    return JSONResponse(status_code=500, content={"detail": "A database error occurred."})


@app.get("/health", tags=["Health"], summary="Is the API running?")
def health_check():
    return {"status": "ok"}


for r in (auth.router, users.router, rides.router, queue.router, admin.router):
    app.include_router(r)
