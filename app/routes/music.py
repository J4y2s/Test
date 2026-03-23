import logging
import os
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.database import MusicGeneration, GenerationStatus, get_db
from app.models.schemas import (
    GenerationRequest,
    GenerationResponse,
    GenerationListResponse,
)
from app.services.music_generator import music_generator
from config import settings

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/music", tags=["music"])


# ---------------------------------------------------------------------------
# Background task
# ---------------------------------------------------------------------------


async def _run_generation(generation_id: str, request: GenerationRequest) -> None:
    """Run music generation in the background and update DB record."""
    from datetime import datetime
    from app.models.database import AsyncSessionLocal

    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(MusicGeneration).where(MusicGeneration.id == generation_id)
        )
        record = result.scalar_one_or_none()
        if record is None:
            logger.error("Generation record %s not found", generation_id)
            return

        record.status = GenerationStatus.PROCESSING
        await db.commit()

        try:
            gen_result = await music_generator.generate(
                prompt=request.prompt,
                style=request.style.value if request.style else None,
                duration=request.duration,
                temperature=request.temperature,
                top_k=request.top_k,
                top_p=request.top_p,
                cfg_coef=request.cfg_coef,
            )

            file_path = gen_result["file_path"]
            file_name = Path(file_path).name

            record.status = GenerationStatus.COMPLETED
            record.file_path = file_path
            record.file_url = f"/api/music/audio/{file_name}"
            record.model_used = gen_result.get("model_used")
            record.duration_seconds = gen_result.get("duration_seconds")
            record.completed_at = datetime.utcnow()

        except Exception as exc:
            logger.exception("Generation %s failed: %s", generation_id, exc)
            record.status = GenerationStatus.FAILED
            record.error_message = str(exc)
            record.completed_at = datetime.utcnow()

        await db.commit()


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------


@router.post("/generate", response_model=GenerationResponse, status_code=202)
async def generate_music(
    request: GenerationRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    """
    Submit a music generation request.

    Returns immediately with a generation ID and PENDING status.
    Poll `/api/music/{id}` to check progress.
    """
    record = MusicGeneration(
        prompt=request.prompt,
        style=request.style.value if request.style else None,
        duration=request.duration,
        status=GenerationStatus.PENDING,
    )
    db.add(record)
    await db.commit()
    await db.refresh(record)

    background_tasks.add_task(_run_generation, record.id, request)

    return GenerationResponse(**record.to_dict())


@router.get("/{generation_id}", response_model=GenerationResponse)
async def get_generation(generation_id: str, db: AsyncSession = Depends(get_db)):
    """Get the status and result of a generation by ID."""
    result = await db.execute(
        select(MusicGeneration).where(MusicGeneration.id == generation_id)
    )
    record = result.scalar_one_or_none()
    if record is None:
        raise HTTPException(status_code=404, detail="Generation not found")
    return GenerationResponse(**record.to_dict())


@router.get("/", response_model=GenerationListResponse)
async def list_generations(
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    """List all generation requests (paginated)."""
    offset = (page - 1) * per_page

    total_result = await db.execute(select(func.count(MusicGeneration.id)))
    total = total_result.scalar()

    items_result = await db.execute(
        select(MusicGeneration)
        .order_by(MusicGeneration.created_at.desc())
        .offset(offset)
        .limit(per_page)
    )
    items = [GenerationResponse(**r.to_dict()) for r in items_result.scalars()]

    return GenerationListResponse(items=items, total=total, page=page, per_page=per_page)


@router.get("/audio/{filename}")
async def serve_audio(filename: str):
    """Serve a generated audio file."""
    # Prevent path traversal
    if ".." in filename or "/" in filename:
        raise HTTPException(status_code=400, detail="Invalid filename")

    file_path = Path(settings.output_dir) / filename
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Audio file not found")

    return FileResponse(
        path=str(file_path),
        media_type="audio/wav",
        filename=filename,
    )


@router.delete("/{generation_id}", status_code=204)
async def delete_generation(generation_id: str, db: AsyncSession = Depends(get_db)):
    """Delete a generation record and its audio file."""
    result = await db.execute(
        select(MusicGeneration).where(MusicGeneration.id == generation_id)
    )
    record = result.scalar_one_or_none()
    if record is None:
        raise HTTPException(status_code=404, detail="Generation not found")

    if record.file_path and Path(record.file_path).exists():
        os.remove(record.file_path)

    await db.delete(record)
    await db.commit()
