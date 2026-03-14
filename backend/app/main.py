"""
main.py — FastAPI application entry point

This is where the app is assembled:
  - CORS middleware (allows the React frontend to call this backend)
  - Routes registered under /api prefix
  - Startup event to pre-load the embedding model
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

from app.core.config import settings
from app.api.routes import router
from app.services.vector_store import get_embedding_model


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Runs on startup: pre-loads the embedding model so the first request isn't slow.
    The model is ~80MB and takes ~3 seconds to load — better to do it at startup.
    """
    print(f"Starting PDF QA Bot — LLM provider: {settings.LLM_PROVIDER}")
    print(f"LLM: {settings.llm_model} @ {settings.llm_base_url}")
    get_embedding_model()  # pre-load
    print("Embedding model loaded. Ready.")
    yield
    # Cleanup on shutdown (nothing needed here)


app = FastAPI(
    title="PDF QA Bot API",
    description="Upload a PDF, ask questions, get streamed answers with citations",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS — allows the frontend (different origin) to call this backend
# In production, CORS_ORIGINS is set to the GitHub Pages URL
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router, prefix="/api")
