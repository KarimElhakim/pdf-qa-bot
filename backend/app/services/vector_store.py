"""
vector_store.py — Embeddings and semantic search

What this does:
  1. Loads a sentence-transformer model to convert text → vectors (embeddings)
  2. Stores those vectors in ChromaDB (an in-memory vector database)
  3. When a question arrives, embeds it and finds the most similar chunks

Why sentence-transformers?
  It runs fully locally, is free, and 'all-MiniLM-L6-v2' is small (80MB)
  but surprisingly good at finding semantically similar text.

Why ChromaDB in-memory?
  For a PDF QA bot, the user uploads a PDF, asks questions, then leaves.
  There's no need to persist data between sessions — in-memory is perfect,
  identical behavior locally and on Render.com.
"""
import chromadb
from sentence_transformers import SentenceTransformer
from app.core.config import settings
from app.services.pdf_service import TextChunk
from typing import Optional

# Module-level singletons — loaded once, reused on every request
_embedding_model: Optional[SentenceTransformer] = None
_chroma_client: Optional[chromadb.EphemeralClient] = None


def get_embedding_model() -> SentenceTransformer:
    """Load embedding model once and cache it."""
    global _embedding_model
    if _embedding_model is None:
        print(f"Loading embedding model: {settings.EMBEDDING_MODEL}")
        _embedding_model = SentenceTransformer(settings.EMBEDDING_MODEL)
    return _embedding_model


def get_chroma_client() -> chromadb.Client:
    """Get or create the in-memory ChromaDB client."""
    global _chroma_client
    if _chroma_client is None:
        _chroma_client = chromadb.EphemeralClient()
    return _chroma_client


class DocumentStore:
    """
    Manages a single PDF's chunks in ChromaDB.

    Each uploaded PDF gets its own collection (like a table in a database).
    The collection is named by session_id so multiple users don't interfere.
    """

    def __init__(self, session_id: str):
        self.session_id = session_id
        self.collection_name = f"pdf_{session_id}"
        self.client = get_chroma_client()
        self.model = get_embedding_model()

    def index_chunks(self, chunks: list[TextChunk]) -> None:
        """
        Embed all chunks and store them in ChromaDB.
        This is called once after PDF upload.
        """
        # Delete existing collection if re-uploading
        try:
            self.client.delete_collection(self.collection_name)
        except Exception:
            pass

        collection = self.client.create_collection(
            name=self.collection_name,
            metadata={"hnsw:space": "cosine"},  # cosine similarity for text
        )

        texts = [chunk.text for chunk in chunks]
        embeddings = self.model.encode(texts, show_progress_bar=False).tolist()

        collection.add(
            ids=[str(chunk.chunk_index) for chunk in chunks],
            embeddings=embeddings,
            documents=texts,
            metadatas=[{
                "page_number": chunk.page_number,
                "source_filename": chunk.source_filename,
                "chunk_index": chunk.chunk_index,
            } for chunk in chunks],
        )

    def search(self, query: str, top_k: int = 5) -> list[dict]:
        """
        Find the top_k most relevant chunks for a given question.

        Returns list of dicts with 'text', 'page_number', 'score'
        """
        try:
            collection = self.client.get_collection(self.collection_name)
        except Exception:
            return []

        query_embedding = self.model.encode([query], show_progress_bar=False).tolist()

        results = collection.query(
            query_embeddings=query_embedding,
            n_results=min(top_k, collection.count()),
            include=["documents", "metadatas", "distances"],
        )

        chunks = []
        for i, doc in enumerate(results["documents"][0]):
            chunks.append({
                "text": doc,
                "page_number": results["metadatas"][0][i]["page_number"],
                "source_filename": results["metadatas"][0][i]["source_filename"],
                "relevance_score": round(1 - results["distances"][0][i], 3),  # convert distance → similarity
            })

        return chunks

    def delete(self) -> None:
        """Clean up when session ends."""
        try:
            self.client.delete_collection(self.collection_name)
        except Exception:
            pass
