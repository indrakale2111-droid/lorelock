"""FastAPI entry point for LoreLock (API + Production React SPA Host)."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

from backend.app.api.routes import router as api_router
from backend.app.config import get_settings

settings = get_settings()
PROJECT_ROOT = Path(__file__).resolve().parents[2]
FRONTEND_DIST_DIR = (PROJECT_ROOT / "frontend" / "dist").resolve()

app = FastAPI(
    title="LoreLock API",
    version=settings.app_version,
    description=(
        "Deterministic World-State Knowledge Graph & Contradiction Firewall "
        "for Generative AI NPCs"
    ),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:8000",
        "http://127.0.0.1:8000",
        "http://localhost:8080",
        "http://127.0.0.1:8080",
    ],
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1|\[::1\])(:\d+)?$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router)


class HealthResponse(BaseModel):
    """Typed JSON response returned by GET /health (backward-compatible)."""

    status: str
    service: str
    version: str
    phase: str
    environment: str
    gemini_model_configured: str
    gemini_api_key_set: bool


@app.get("/health", response_model=HealthResponse, tags=["System"])
def health_check() -> HealthResponse:
    """Verify the backend is running and report safe configuration status.

    Security note: Only returns a boolean indicating whether GEMINI_API_KEY
    is configured—never the raw API key itself.
    """
    current_settings = get_settings()
    return HealthResponse(
        status="ok",
        service="lorelock-backend",
        version=current_settings.app_version,
        phase="phase-1-foundation",
        environment=current_settings.app_env,
        gemini_model_configured=current_settings.gemini_model,
        gemini_api_key_set=current_settings.has_real_gemini_key,
    )


@app.get("/{full_path:path}", include_in_schema=False)
def serve_spa_or_404(full_path: str):
    """Serve compiled React static files in single-container production mode."""
    if full_path.startswith("api/") or full_path == "api":
        raise HTTPException(status_code=404, detail="API route not found.")

    index_file = FRONTEND_DIST_DIR / "index.html"
    if not index_file.is_file():
        if full_path == "":
            return JSONResponse(
                {
                    "service": "lorelock-backend",
                    "status": "ok",
                    "message": (
                        "Frontend build not found at frontend/dist. "
                        "Run 'npm run build' inside frontend/ or visit /docs for OpenAPI."
                    ),
                }
            )
        raise HTTPException(status_code=404, detail="Not found.")

    if full_path:
        candidate = (FRONTEND_DIST_DIR / full_path).resolve()
        if candidate.is_relative_to(FRONTEND_DIST_DIR) and candidate.is_file():
            return FileResponse(candidate)

    return FileResponse(index_file)
