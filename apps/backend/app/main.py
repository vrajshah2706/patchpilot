"""
This is the main entry point for the PatchPilot backend application.
It defines the FastAPI app and its routes
"""

import logging
from typing import Annotated

from fastapi import Depends, FastAPI
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.routes import auth, users
from app.db import get_db

logger = logging.getLogger(__name__)
app = FastAPI(title="PatchPilot")

app.include_router(auth.router)
app.include_router(users.router)


@app.get("/")
def read_root():
    return {"message": "Welcome to the PatchPilot"}


@app.get("/health")
def health_check(db: Annotated[Session, Depends(get_db)]):
    """Readiness check: returns 200 if the database is reachable, 503 otherwise."""

    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError:
        # Full traceback goes to the server logs, the client gets a generic message.
        logger.exception("Database health check failed")
        return JSONResponse(
            status_code=503,
            content={"status": "error", "message": "Database unavailable"},
        )

    return {"status": "ok", "message": "Database reachable"}
