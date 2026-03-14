"""
config.py — Central configuration loaded from .env

Everything the app needs to know about its environment lives here.
One import gives you access to all settings anywhere in the codebase.
"""
from pydantic_settings import BaseSettings
from typing import Literal


class Settings(BaseSettings):
    # LLM provider switch — this is the only thing that changes between local and deployed
    LLM_PROVIDER: Literal["local", "groq"] = "local"

    # Ollama (local)
    OLLAMA_BASE_URL: str = "http://localhost:11434/v1"
    OLLAMA_MODEL: str = "llama3.2"

    # Groq (deployed)
    GROQ_API_KEY: str = ""
    GROQ_MODEL: str = "llama-3.3-70b-versatile"

    # Backend
    BACKEND_PORT: int = 8000
    CORS_ORIGINS: str = "http://localhost:5173"

    # Embeddings
    EMBEDDING_MODEL: str = "all-MiniLM-L6-v2"

    @property
    def llm_base_url(self) -> str:
        return self.OLLAMA_BASE_URL if self.LLM_PROVIDER == "local" else "https://api.groq.com/openai/v1"

    @property
    def llm_model(self) -> str:
        return self.OLLAMA_MODEL if self.LLM_PROVIDER == "local" else self.GROQ_MODEL

    @property
    def llm_api_key(self) -> str:
        return "ollama" if self.LLM_PROVIDER == "local" else self.GROQ_API_KEY

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",")]

    class Config:
        env_file = ".env"
        extra = "ignore"


settings = Settings()
