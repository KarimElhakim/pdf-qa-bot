"""
routes.py — FastAPI endpoints

Endpoints:
  POST /api/upload   — accepts a PDF, processes it, returns session_id
  POST /api/ask      — accepts question + session_id, streams the answer
  GET  /api/health   — confirms backend is alive (used by Render health checks)
"""
import uuid
from fastapi import APIRouter, UploadFile, File, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from app.services.pdf_service import extract_chunks, get_pdf_metadata
from app.services.vector_store import DocumentStore
from app.services.llm_service import stream_answer

router = APIRouter()

# In-memory registry of active sessions
# session_id → DocumentStore
# (cleared when server restarts — that's fine for this use case)
_sessions: dict[str, DocumentStore] = {}


# ─── Request / Response Models ───────────────────────────────────────────────

class UploadResponse(BaseModel):
    session_id: str
    filename: str
    page_count: int
    chunk_count: int
    message: str


class AskRequest(BaseModel):
    session_id: str
    question: str


# ─── Endpoints ────────────────────────────────────────────────────────────────

@router.get("/health")
async def health_check():
    """Render.com pings this to verify the service is up."""
    return {"status": "ok"}


@router.post("/upload", response_model=UploadResponse)
async def upload_pdf(file: UploadFile = File(...)):
    """
    Upload a PDF → extract text → embed chunks → store in vector DB.

    Returns a session_id the frontend uses for all follow-up questions.
    """
    if not file.filename.endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported")

    pdf_bytes = await file.read()

    if len(pdf_bytes) > 50 * 1024 * 1024:  # 50MB limit
        raise HTTPException(status_code=400, detail="PDF too large (max 50MB)")

    # Extract metadata and chunks
    metadata = get_pdf_metadata(pdf_bytes)
    chunks = extract_chunks(pdf_bytes, file.filename)

    if not chunks:
        raise HTTPException(status_code=422, detail="Could not extract text from PDF (may be scanned/image-only)")

    # Create a session and index the chunks
    session_id = str(uuid.uuid4())
    store = DocumentStore(session_id)
    store.index_chunks(chunks)
    _sessions[session_id] = store

    return UploadResponse(
        session_id=session_id,
        filename=file.filename,
        page_count=metadata["page_count"],
        chunk_count=len(chunks),
        message=f"Ready — {len(chunks)} chunks indexed from {metadata['page_count']} pages",
    )


@router.post("/ask")
async def ask_question(request: AskRequest):
    """
    Ask a question about the uploaded PDF.

    Returns a streaming Server-Sent Events (SSE) response.
    The frontend reads this as a stream and renders tokens as they arrive.
    """
    store = _sessions.get(request.session_id)
    if not store:
        raise HTTPException(status_code=404, detail="Session not found — please upload a PDF first")

    if not request.question.strip():
        raise HTTPException(status_code=400, detail="Question cannot be empty")

    # Find the most relevant chunks for this question
    context_chunks = store.search(request.question, top_k=5)

    if not context_chunks:
        raise HTTPException(status_code=422, detail="Could not find relevant content in the document")

    async def event_stream():
        """
        Formats each token as a Server-Sent Event.
        SSE format: each line starts with 'data: ', ends with double newline.
        The frontend's EventSource API reads these automatically.
        """
        # First, send the source citations so the frontend can show them immediately
        sources = list({chunk["page_number"] for chunk in context_chunks})
        sources.sort()
        yield f"data: {{\"type\": \"sources\", \"pages\": {sources}}}\n\n"

        # Then stream the answer tokens
        async for token in stream_answer(request.question, context_chunks):
            # Escape any newlines in the token for valid SSE format
            safe_token = token.replace("\n", "\\n")
            yield f"data: {{\"type\": \"token\", \"text\": \"{safe_token}\"}}\n\n"

        # Signal completion
        yield "data: {\"type\": \"done\"}\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",  # disables Nginx buffering (needed on Render)
        },
    )


@router.delete("/session/{session_id}")
async def delete_session(session_id: str):
    """Clean up a session's vector data when the user is done."""
    store = _sessions.pop(session_id, None)
    if store:
        store.delete()
    return {"status": "deleted"}
