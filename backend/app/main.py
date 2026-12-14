from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import auth, builds, dashboard, mcp_bridge, notifications, repositories, webhooks
from app.core.config import get_settings
from app.db.session import ACTIVE_DB_BACKEND, Base, SessionLocal, engine
from app.services.seed_service import seed_demo_data


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Ensure tables exist and seed demo dataset when DEMO_MODE=true
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_demo_data(db)
    finally:
        db.close()
    yield


settings = get_settings()

app = FastAPI(
    title="DeployBot API",
    description="AI-Powered CI/CD Failure Explainer and Fix Assistant",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", tags=["Health"])
def health_check():
    return {
        "status": "ok",
        "service": "deploybot-api",
        "database_backend": ACTIVE_DB_BACKEND,
        "demo_mode": settings.DEMO_MODE,
    }


app.include_router(auth.router, prefix="/api/v1")
app.include_router(dashboard.router, prefix="/api/v1")
app.include_router(repositories.router, prefix="/api/v1")
app.include_router(builds.router, prefix="/api/v1")
app.include_router(webhooks.router, prefix="/api/v1")
app.include_router(notifications.router, prefix="/api/v1")
app.include_router(mcp_bridge.router, prefix="/api/v1")
