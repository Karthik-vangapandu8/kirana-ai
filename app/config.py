import os
from dotenv import load_dotenv
from pathlib import Path

# Load environment variables from .env (project root or app/)
BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

PORT = int(os.getenv("PORT", "8001"))

# Redis
REDIS_HOST = os.getenv("REDIS_HOST", "127.0.0.1")
REDIS_PORT = int(os.getenv("REDIS_PORT", "6379"))

# PostgreSQL
DB_MAX_CONN = 20
DB_HOST = os.getenv("DB_HOST", "127.0.0.1")
DB_PORT = int(os.getenv("DB_PORT", "5433"))
DB_NAME = os.getenv("DB_NAME", "kirana_db")
DB_USER = os.getenv("DB_USER", "postgres")
DB_PASSWORD = os.getenv("DB_PASSWORD", "kiranapass")

# Gemini
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
if not GEMINI_API_KEY:
    raise RuntimeError("GEMINI_API_KEY is missing. Check your .env file.")

LLM_MODEL = "gemini-3.5-flash-lite"
EMBEDDING_MODEL = "gemini-embedding-001"

# Cache Settings
PRODUCTS_TTL_SECONDS = 30
EXACT_TTL_SECONDS = 60
SEMANTIC_CACHE_KEY = "ask_semantic_cache"
SEMANTIC_SIMILARITY_THRESHOLD = 0.88
SEMANTIC_MAX_ENTRIES = 50
SEMANTIC_TTL_SECONDS = 120