"""
llm_service.py — LLM integration with streaming

What this does:
  1. Takes a user question + relevant PDF chunks
  2. Builds a prompt that tells the LLM to answer using only the provided context
  3. Streams the response token-by-token back to the frontend

Why OpenAI client for both Ollama and Groq?
  Both Ollama and Groq implement the OpenAI API spec.
  We just point the client at a different base_url — zero code changes needed.

Why streaming?
  A good answer might take 5-10 seconds to generate fully.
  Streaming shows the user text as it's generated — feels instant,
  prevents HTTP timeouts, and is what every modern AI chat app does.
"""
from openai import AsyncOpenAI
from app.core.config import settings
from typing import AsyncGenerator


def get_llm_client() -> AsyncOpenAI:
    """
    Build the LLM client based on LLM_PROVIDER env var.
    Local  → points at Ollama (http://localhost:11434/v1)
    Groq   → points at Groq API (https://api.groq.com/openai/v1)
    """
    return AsyncOpenAI(
        base_url=settings.llm_base_url,
        api_key=settings.llm_api_key,
    )


def build_prompt(question: str, context_chunks: list[dict]) -> tuple[str, str]:
    """
    Build system + user prompts for the LLM.

    The system prompt tells the model its role and constraints.
    The user prompt contains the question + extracted PDF context.

    Returns: (system_prompt, user_prompt)
    """
    system_prompt = """You are an expert document analyst. Answer questions based ONLY on the provided PDF context.

Rules:
- Only use information from the context below
- Always cite the page number(s) where you found the answer using [Page X] format
- If the answer is not in the context, say "I couldn't find that information in the document"
- Be concise but complete
- If multiple pages are relevant, cite all of them"""

    # Format context chunks with page numbers clearly labeled
    context_text = "\n\n".join([
        f"[Page {chunk['page_number']}]\n{chunk['text']}"
        for chunk in context_chunks
    ])

    user_prompt = f"""Context from PDF:
---
{context_text}
---

Question: {question}

Answer (cite page numbers):"""

    return system_prompt, user_prompt


async def stream_answer(
    question: str,
    context_chunks: list[dict],
) -> AsyncGenerator[str, None]:
    """
    Stream the LLM's answer token by token.

    This is an async generator — the FastAPI endpoint iterates over it
    and sends each token as a Server-Sent Event to the frontend.
    """
    client = get_llm_client()
    system_prompt, user_prompt = build_prompt(question, context_chunks)

    stream = await client.chat.completions.create(
        model=settings.llm_model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        stream=True,
        temperature=0.1,      # low temp = more factual, less creative
        max_tokens=1024,
    )

    async for chunk in stream:
        delta = chunk.choices[0].delta.content
        if delta:
            yield delta
