import json
import math
import re
from google import genai

import config
from db import cache

client = genai.Client(api_key=config.GEMINI_API_KEY)

WORD_TO_NUM = {
    "one": "1",
    "two": "2",
    "three": "3",
    "four": "4",
    "five": "5",
    "six": "6",
    "seven": "7",
    "eight": "8",
    "nine": "9",
    "ten": "10",
}


def extract_quantities(text: str) -> list[str]:
    """Extract numeric quantities (including basic number words) in order."""
    tokens = re.findall(r"\b[a-z0-9]+\b", text.lower())
    return [WORD_TO_NUM.get(t, t) for t in tokens if t.isdigit() or t in WORD_TO_NUM]


def get_embedding(text: str) -> list[float]:
    """Convert text into a vector embedding using the configured embedding model."""
    resp = client.models.embed_content(
        model=config.EMBEDDING_MODEL,
        contents=text,
    )
    return resp.embeddings[0].values


def cosine_similarity(a: list[float], b: list[float]) -> float:
    """Measure directional similarity between two vectors (0.0 to 1.0)."""
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)


def get_exact_cached_answer(normalized_q: str) -> str | None:
    return cache.get(f"ask_cache:{normalized_q}")


def find_semantic_cached_answer(
    normalized_q: str, query_vec: list[float]
) -> tuple[str | None, float]:
    """Return (answer, best_score) only if similarity meets threshold AND quantities match."""
    incoming_qty = extract_quantities(normalized_q)
    entries = cache.lrange(config.SEMANTIC_CACHE_KEY, 0, config.SEMANTIC_MAX_ENTRIES - 1)
    best_score = 0.0
    best_answer = None

    for raw in entries:
        entry = json.loads(raw)
        # Quantity guard: prevent reusing "2 Maggi" answer for "3 Maggi"
        if extract_quantities(entry["question"]) != incoming_qty:
            continue

        score = cosine_similarity(query_vec, entry["vector"])
        if score > best_score:
            best_score = score
            best_answer = entry["answer"]

    if best_answer and best_score >= config.SEMANTIC_SIMILARITY_THRESHOLD:
        return best_answer, best_score
    return None, best_score


def save_to_caches(normalized_q: str, query_vec: list[float], answer: str) -> None:
    """Store answer in both exact and semantic Redis caches."""
    cache.set(f"ask_cache:{normalized_q}", answer, ex=config.EXACT_TTL_SECONDS)
    cache.lpush(
        config.SEMANTIC_CACHE_KEY,
        json.dumps({
            "question": normalized_q,
            "vector": query_vec,
            "answer": answer,
        }),
    )
    cache.ltrim(config.SEMANTIC_CACHE_KEY, 0, config.SEMANTIC_MAX_ENTRIES - 1)
    cache.expire(config.SEMANTIC_CACHE_KEY, config.SEMANTIC_TTL_SECONDS)


def generate_grounded_answer(question: str, products: list[dict]) -> str:
    """Call Gemini grounded strictly on live PostgreSQL inventory."""
    catalog_text = "\n".join(
        f"- {p['name']}: Rs. {p['price']}" for p in products
    )
    prompt = f"""You are a helpful kirana store assistant.
Answer the customer's question using ONLY the inventory and prices below.
If an item is not listed, say it is out of stock. Keep the answer concise (1-2 sentences).

Inventory:
{catalog_text}

Customer question: {question}"""

    response = client.models.generate_content(
        model=config.LLM_MODEL,
        contents=prompt,
    )
    return response.text.strip()