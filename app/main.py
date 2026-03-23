import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.models.database import init_db
from app.models.schemas import HealthResponse
from app.routes.music import router as music_router
from app.services.music_generator import music_generator
from config import settings

logging.basicConfig(
    level=logging.DEBUG if settings.debug else logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    logger.info("Starting %s v%s …", settings.app_name, settings.app_version)

    # Ensure output/upload directories exist
    Path(settings.output_dir).mkdir(parents=True, exist_ok=True)
    Path(settings.upload_dir).mkdir(parents=True, exist_ok=True)

    # Initialise database
    await init_db()
    logger.info("Database initialised")

    # Load ML model
    try:
        music_generator.load_model()
    except Exception as exc:
        logger.warning("Model loading failed (%s) – running in mock mode", exc)

    yield

    # Shutdown (nothing special needed)
    logger.info("Shutting down …")


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "AI-powered music generation API using Meta's MusicGen. "
        "Generate music from text descriptions in seconds."
    ),
    lifespan=lifespan,
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routers
app.include_router(music_router)

# Serve static frontend
frontend_dir = Path(__file__).parent.parent / "frontend"
if frontend_dir.exists():
    app.mount("/", StaticFiles(directory=str(frontend_dir), html=True), name="frontend")


# ---------------------------------------------------------------------------
# Health endpoint
# ---------------------------------------------------------------------------


@app.get("/health", response_model=HealthResponse, tags=["system"])
async def health():
    return HealthResponse(
        status="ok",
        model_loaded=music_generator.is_loaded,
        model_name=settings.model_name,
        device=music_generator.device,
        version=settings.app_version,
    )
