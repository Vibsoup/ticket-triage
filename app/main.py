"""App entry point. Run with:  uvicorn app.main:app --reload"""
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.config import get_settings
from app.db import init_db
from app.routers import tickets
from app.security import SECURITY_HEADERS

settings = get_settings()
logging.basicConfig(level=logging.INFO)
log = logging.getLogger("app")

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()  # create tables on startup
    log.info("Started %s in %s mode", settings.app_name, settings.environment)
    yield


app = FastAPI(
    title=settings.app_name,
    lifespan=lifespan,
    # Hide interactive docs in production to reduce attack surface.
    docs_url=None if settings.is_production else "/docs",
    redoc_url=None,
)

# CORS: only the origins listed in CORS_ORIGINS may call the API from a browser.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Content-Type", "X-API-Key"],
)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    for key, value in SECURITY_HEADERS.items():
        # Swagger UI at /docs loads scripts from a CDN, so skip the strict CSP there.
        if key == "Content-Security-Policy" and request.url.path.startswith("/docs"):
            continue
        response.headers.setdefault(key, value)
    return response


@app.exception_handler(Exception)
async def unhandled_error(request: Request, exc: Exception):
    # Log full details server-side; send a generic message to the client so
    # stack traces (file paths, SQL, secrets) never leak.
    log.exception("Unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})


app.include_router(tickets.router)


@app.get("/api/health", tags=["meta"])
def health():
    return {"status": "ok", "ai_enabled": settings.anthropic_api_key is not None}


app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(STATIC_DIR / "index.html")
