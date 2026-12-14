from fastapi import APIRouter, Depends, Response

from app.auth import require_service_jwt
from app.pdf import PdfDocument, render_pdf

router = APIRouter(
    prefix="/documents", tags=["Documents"], dependencies=[Depends(require_service_jwt)]
)


@router.post("/pdf")
def generate_pdf(document: PdfDocument) -> Response:
    """Build a PDF from a title + typed sections.

    Same protection as `/decks/export` (`require_service_jwt`). A synchronous
    route (`def`) on purpose: rendering is CPU-bound and FastAPI runs it in a
    threadpool without blocking the event loop. The PDF is built in memory.
    """
    return Response(content=render_pdf(document), media_type="application/pdf")
