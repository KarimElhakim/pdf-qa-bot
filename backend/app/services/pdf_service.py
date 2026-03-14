"""
pdf_service.py — PDF extraction and chunking

What this does:
  1. Takes a PDF file uploaded by the user
  2. Extracts text page by page using PyMuPDF
  3. Splits text into chunks with overlap (so sentences aren't cut off)
  4. Tags every chunk with its page number for citations

Why chunks? LLMs have a context limit. A 100-page PDF is too big to send at once.
We split it into pieces, find the most relevant ones to the user's question,
and only send those — this is called RAG (Retrieval Augmented Generation).
"""
import fitz  # PyMuPDF
from dataclasses import dataclass


@dataclass
class TextChunk:
    """A piece of PDF text with its location metadata."""
    text: str
    page_number: int       # 1-indexed for human-readable citations
    chunk_index: int       # position in the full list of chunks
    source_filename: str


def extract_chunks(pdf_bytes: bytes, filename: str, chunk_size: int = 500, overlap: int = 100) -> list[TextChunk]:
    """
    Extract text from a PDF and split into overlapping chunks.

    Args:
        pdf_bytes:   raw bytes of the uploaded PDF
        filename:    original filename (used in citations)
        chunk_size:  target words per chunk
        overlap:     words shared between adjacent chunks (prevents context loss at boundaries)

    Returns:
        list of TextChunk objects ready to be embedded
    """
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    chunks: list[TextChunk] = []
    chunk_index = 0

    for page_num in range(len(doc)):
        page = doc[page_num]
        page_text = page.get_text().strip()

        if not page_text:
            continue  # skip blank/image-only pages

        # Split page text into words, then build chunks
        words = page_text.split()
        start = 0

        while start < len(words):
            end = start + chunk_size
            chunk_words = words[start:end]
            chunk_text = " ".join(chunk_words).strip()

            if chunk_text:
                chunks.append(TextChunk(
                    text=chunk_text,
                    page_number=page_num + 1,  # convert 0-indexed to 1-indexed
                    chunk_index=chunk_index,
                    source_filename=filename,
                ))
                chunk_index += 1

            # Move forward by (chunk_size - overlap) to create sliding window
            start += chunk_size - overlap

    doc.close()
    return chunks


def get_pdf_metadata(pdf_bytes: bytes) -> dict:
    """Extract basic metadata from a PDF (title, page count, etc.)"""
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    meta = doc.metadata
    page_count = len(doc)
    doc.close()

    return {
        "page_count": page_count,
        "title": meta.get("title", ""),
        "author": meta.get("author", ""),
    }
