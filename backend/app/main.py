import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy import select, text
from sqlalchemy.exc import SQLAlchemyError

from .api import router
from .auth import router as auth_router
from .db import SessionLocal
from .demo import router as demo_router
from .models import SchemaVersion

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    with SessionLocal() as db:
        version = db.scalar(select(SchemaVersion.version))
        if version is None or version < 2:
            raise RuntimeError("Apply the db migrations before starting the API")
    yield


app = FastAPI(title="Visitors App API", version="1.0.0", lifespan=lifespan)
app.include_router(auth_router)
app.include_router(router)
app.include_router(demo_router)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(SQLAlchemyError)
async def database_error(request: Request, exc: SQLAlchemyError):
    logger.error("Database operation failed", exc_info=exc)
    return JSONResponse(status_code=503, content={"detail": "Database is unavailable. Please try again later."})


@app.get("/api/health")
def health():
    with SessionLocal() as db:
        db.execute(text("SELECT 1"))
    return {"status": "ok"}
