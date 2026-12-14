import shutil
from pathlib import Path
from uuid import UUID

from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask
from pydantic import BaseModel, Field

from app.auth import require_service_jwt
from app.config import get_settings
from app.errors import ValidationError
from app.generator import CardInput, generate_deck_package

router = APIRouter(prefix="/decks", tags=["Decks"], dependencies=[Depends(require_service_jwt)])


class CardPayload(BaseModel):
    id: UUID
    front: str
    back: str
    front_description: str
    back_description: str
    notes: str = ""


class ExportDeckRequest(BaseModel):
    deck_id: UUID
    deck_title: str
    cards: list[CardPayload] = Field(default_factory=list)


@router.post("/export")
def export_deck(payload: ExportDeckRequest) -> FileResponse:
    """Build and return an `.apkg` from the submitted cards.

    A synchronous route (`def`, not `async def`) on purpose: generation blocks
    (one gTTS network call per card) and FastAPI runs `def` routes in a
    threadpool — with `async def` it would block the whole event loop,
    including the health check.
    """
    if not payload.cards:
        raise ValidationError("At least one card is required to export a deck")

    settings = get_settings()
    if len(payload.cards) > settings.max_cards_per_export:
        raise ValidationError(
            f"A deck export is limited to {settings.max_cards_per_export} cards"
        )

    cards = [
        CardInput(**{**card.model_dump(), "id": str(card.id)}) for card in payload.cards
    ]
    output_path = generate_deck_package(
        deck_id=str(payload.deck_id),
        deck_title=payload.deck_title,
        cards=cards,
        output_dir=Path(settings.audio_output_dir),
    )

    return FileResponse(
        path=output_path,
        filename=output_path.name,
        media_type="application/octet-stream",
        # the working directory is unique per request — deleted after the
        # response is sent (nothing piles up on the volume)
        background=BackgroundTask(shutil.rmtree, output_path.parent, ignore_errors=True),
    )
