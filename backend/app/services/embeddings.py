import asyncio
import math
import threading
from collections.abc import Callable, Iterable, Sequence

from fastembed import TextEmbedding

from app.core.config import settings

MODEL_NAME = "BAAI/bge-small-en-v1.5"
VECTOR_SIZE = 384
CHUNK_SIZE = 1500

_model: TextEmbedding | None = None
_embedder: Callable[[Sequence[str]], Iterable[Sequence[float]]] | None = None
_model_lock = threading.Lock()


def set_embedder(
    embedder: Callable[[Sequence[str]], Iterable[Sequence[float]]] | None,
) -> None:
    global _embedder
    _embedder = embedder


def _get_model() -> TextEmbedding:
    global _model
    if _model is None:
        with _model_lock:
            if _model is None:
                _model = TextEmbedding(
                    model_name=MODEL_NAME,
                    cache_dir=str(settings.fastembed_cache_dir),
                    cuda=False,
                )
    return _model


def _chunks(text: str) -> list[str]:
    lines = text.splitlines()
    chunks: list[str] = []
    current: list[str] = []
    current_length = 0

    def flush() -> None:
        nonlocal current, current_length
        if current:
            chunks.append("\n".join(current))
            current = []
            current_length = 0

    for line in lines:
        while len(line) > CHUNK_SIZE:
            flush()
            chunks.append(line[:CHUNK_SIZE])
            line = line[CHUNK_SIZE:]
        if current and current_length + len(line) + 1 > CHUNK_SIZE:
            flush()
        current.append(line)
        current_length += len(line) + 1
    flush()
    return [chunk for chunk in chunks if chunk.strip()]


def _normalize(vector: Sequence[float]) -> list[float]:
    if len(vector) != VECTOR_SIZE:
        raise ValueError(f"Expected {VECTOR_SIZE}-dimensional embedding, got {len(vector)}")
    norm = math.sqrt(sum(float(value) ** 2 for value in vector))
    if norm == 0:
        return [0.0] * VECTOR_SIZE
    return [float(value) / norm for value in vector]


def embed(text: str) -> list[float]:
    chunks = _chunks(text)
    if not chunks:
        return [0.0] * VECTOR_SIZE
    vectors = list(_embedder(chunks) if _embedder is not None else _get_model().embed(chunks))
    if len(vectors) != len(chunks):
        raise ValueError("Embedder returned a different number of vectors than input chunks")
    average = [
        sum(float(vector[index]) for vector in vectors) / len(vectors)
        for index in range(VECTOR_SIZE)
    ]
    return _normalize(average)


async def embed_async(text: str) -> list[float]:
    return await asyncio.to_thread(embed, text)


def cosine_similarity(a: Sequence[float], b: Sequence[float]) -> float:
    if len(a) != len(b):
        raise ValueError("Cannot compare embeddings with different dimensions")
    norm_a = math.sqrt(sum(float(value) ** 2 for value in a))
    norm_b = math.sqrt(sum(float(value) ** 2 for value in b))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return sum(float(left) * float(right) for left, right in zip(a, b)) / (norm_a * norm_b)
