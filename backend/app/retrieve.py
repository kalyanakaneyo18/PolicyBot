import logging
from dataclasses import dataclass

import numpy as np

from app.config import PROJECT_ROOT, Settings
from app.ingest import Chunk, IndexStore, embed_texts, tokenize

logger = logging.getLogger(__name__)
LOG_PATH = PROJECT_ROOT / "retrieve_log.md"


@dataclass
class Retrieval:
    chunks: list[Chunk]
    best_bm25: float
    best_dense: float


def top_ids(scores: np.ndarray, top_k: int) -> list[int]:
    ranked = np.argsort(scores)[::-1][:top_k]
    return [int(index) for index in ranked]


def cosine_similarity(query: np.ndarray, vectors: np.ndarray) -> np.ndarray:
    query_norm = np.linalg.norm(query)
    vector_norms = np.linalg.norm(vectors, axis=1)
    return (vectors @ query) / (vector_norms * query_norm)


def bm25_search(store: IndexStore, question: str, top_k: int) -> tuple[list[int], np.ndarray]:
    scores = np.asarray(store.bm25.get_scores(tokenize(question)), dtype="float32")
    return top_ids(scores, min(top_k, len(store.chunks))), scores


def cosine_search(store: IndexStore, question: str, top_k: int) -> tuple[list[int], np.ndarray]:
    query = embed_texts(store.embedder, [question])[0]
    vectors = np.zeros((len(store.chunks), store.faiss_index.d), dtype="float32")
    store.faiss_index.reconstruct_n(0, len(store.chunks), vectors)
    scores = cosine_similarity(query, vectors)
    return top_ids(scores, min(top_k, len(store.chunks))), scores


def rrf_merge(
    rank_lists: list[list[int]], rrf_k: int, top_k: int
) -> list[tuple[int, float]]:
    scores: dict[int, float] = {}
    for ranks in rank_lists:
        for rank, chunk_id in enumerate(ranks, start=1):
            scores[chunk_id] = scores.get(chunk_id, 0.0) + 1.0 / (rrf_k + rank)
    ordered = sorted(scores, key=lambda chunk_id: scores[chunk_id], reverse=True)
    return [(chunk_id, scores[chunk_id]) for chunk_id in ordered[:top_k]]


def add_chunk(lines: list[str], rank: int, source: str, score: float, text: str) -> None:
    lines.append(f"#### {rank}. {source} ({score:.4f})")
    lines.append("")
    lines.append("Chunk:")
    lines.append("")
    lines.append("```")
    lines.append(text)
    lines.append("```")
    lines.append("")


def write_log(
    store: IndexStore,
    question: str,
    bm25_ids: list[int],
    bm25_scores: np.ndarray,
    dense_ids: list[int],
    dense_scores: np.ndarray,
    fused: list[tuple[int, float]],
    weak: bool,
) -> None:
    lines = [
        f"## {question}",
        "",
        f"Weak retrieval: {'yes' if weak else 'no'}",
        "",
        "### BM25",
        "",
        "| Rank | Source | Score |",
        "|---|---|---|",
    ]
    for rank, chunk_id in enumerate(bm25_ids, start=1):
        chunk = store.chunks[chunk_id]
        lines.append(f"| {rank} | {chunk.source} | {bm25_scores[chunk_id]:.4f} |")
    lines.append("")
    for rank, chunk_id in enumerate(bm25_ids, start=1):
        chunk = store.chunks[chunk_id]
        add_chunk(lines, rank, chunk.source, float(bm25_scores[chunk_id]), chunk.text)

    lines.extend(["### Cosine", "", "| Rank | Source | Score |", "|---|---|---|"])
    for rank, chunk_id in enumerate(dense_ids, start=1):
        chunk = store.chunks[chunk_id]
        lines.append(f"| {rank} | {chunk.source} | {dense_scores[chunk_id]:.4f} |")
    lines.append("")
    for rank, chunk_id in enumerate(dense_ids, start=1):
        chunk = store.chunks[chunk_id]
        add_chunk(lines, rank, chunk.source, float(dense_scores[chunk_id]), chunk.text)

    lines.extend(["### RRF", "", "| Rank | Source | Score |", "|---|---|---|"])
    for rank, (chunk_id, score) in enumerate(fused, start=1):
        chunk = store.chunks[chunk_id]
        lines.append(f"| {rank} | {chunk.source} | {score:.4f} |")
    lines.append("")
    for rank, (chunk_id, score) in enumerate(fused, start=1):
        chunk = store.chunks[chunk_id]
        add_chunk(lines, rank, chunk.source, score, chunk.text)

    if not LOG_PATH.exists():
        LOG_PATH.write_text("# Retrieve log\n\n", encoding="utf-8")
    with LOG_PATH.open("a", encoding="utf-8") as log_file:
        log_file.write("\n".join(lines) + "\n")


def retrieve_hits(store: IndexStore, settings: Settings, question: str) -> Retrieval:
    bm25_ids, bm25_scores = bm25_search(store, question, settings.bm25_top_k)
    dense_ids, dense_scores = cosine_search(store, question, settings.dense_top_k)
    fused = rrf_merge([bm25_ids, dense_ids], settings.rrf_k, settings.retrieve_top_k)
    best_bm25 = float(bm25_scores.max()) if bm25_scores.size else 0.0
    best_dense = float(dense_scores.max()) if dense_scores.size else 0.0
    retrieval = Retrieval(
        chunks=[store.chunks[chunk_id] for chunk_id, _score in fused],
        best_bm25=best_bm25,
        best_dense=best_dense,
    )
    write_log(
        store,
        question,
        bm25_ids,
        bm25_scores,
        dense_ids,
        dense_scores,
        fused,
        is_weak_retrieval(retrieval, settings),
    )
    logger.info("Retrieved %s chunks", len(retrieval.chunks))
    return retrieval


def retrieve(store: IndexStore, settings: Settings, question: str) -> list[Chunk]:
    return retrieve_hits(store, settings, question).chunks


def is_weak_retrieval(retrieval: Retrieval, settings: Settings) -> bool:
    return (
        retrieval.best_bm25 < settings.bm25_min_score
        and retrieval.best_dense < settings.dense_min_score
    )
