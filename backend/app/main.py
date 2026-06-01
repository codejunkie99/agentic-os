"""Agentic OS — Main FastAPI application."""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import settings
from app.core.database import init_db
from app.api.routes import workspace, connectors, events, drift, actions, webhooks, dashboard
from scripts.seed_route import router as seed_router

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan: startup and shutdown."""
    logger.info("🚀 Agentic OS starting up...")
    await init_db()
    logger.info("✅ Database initialized")
    yield
    logger.info("🛑 Agentic OS shutting down...")


app = FastAPI(
    title=settings.APP_NAME,
    description="Closed-loop intelligence layer for engineering teams",
    version="0.1.0",
    lifespan=lifespan,
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.FRONTEND_URL, "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global exception handler
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error", "type": type(exc).__name__},
    )

# Health check
@app.get("/health")
async def health_check():
    return {"status": "ok", "version": "0.1.0"}

# API routes
app.include_router(workspace.router, prefix="/api/v1/workspaces", tags=["Workspaces"])
app.include_router(connectors.router, prefix="/api/v1/connectors", tags=["Connectors"])
app.include_router(events.router, prefix="/api/v1/events", tags=["Events"])
app.include_router(drift.router, prefix="/api/v1/drift", tags=["Drift"])
app.include_router(actions.router, prefix="/api/v1/actions", tags=["Actions"])
app.include_router(webhooks.router, prefix="/webhooks", tags=["Webhooks"])
app.include_router(dashboard.router, prefix="/api/v1/dashboard", tags=["Dashboard"])
app.include_router(seed_router, prefix="/api/v1/workspaces", tags=["Seed"])


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
