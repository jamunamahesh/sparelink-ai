from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from app.config import get_settings
from app.database import Base, SessionLocal, engine
from app.routers import auth, compatibility, execution, intelligence, inventory, plans, requests, supplier
from app.seed import seed_database

settings = get_settings()
limiter = Limiter(key_func=get_remote_address)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_database(db, force_reset=False)
    finally:
        db.close()
    yield


app = FastAPI(
    title="SpareLink AI API",
    description="Agentic AI-Powered Adaptive Industrial Recovery Network — Backend API",
    version=settings.APP_VERSION,
    lifespan=lifespan,
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_origin_regex=r"https://.*\.vercel\.app",
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def safe_exception_handler(_request: Request, exc: Exception):
    return JSONResponse(status_code=500, content={"detail": f"Internal error: {type(exc).__name__}"})


@app.get("/api/health", tags=["Health"])
def health_check():
    return {
        "status": "ok",
        "service": "SpareLink AI",
        "version": settings.APP_VERSION,
        "demo_mode": settings.DEMO_MODE,
        "database_dialect": engine.dialect.name,
    }


app.include_router(auth.router)
app.include_router(inventory.router)
app.include_router(requests.router)
app.include_router(compatibility.router)
app.include_router(plans.router)
app.include_router(supplier.router)
app.include_router(execution.router)
app.include_router(intelligence.router)
