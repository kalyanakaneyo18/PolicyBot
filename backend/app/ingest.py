import json
import logging
import pickle
import re
from dataclasses import asdict, dataclass
from pathlib import Path

import faiss
import numpy as np
from langchain_text_splitters import RecursiveCharacterTextSplitter
from rank_bm25 import BM25Okapi
from sentence_transformers import SentenceTransformer

from app.config import Settings

logger = logging.getLogger(__name__)
TOKEN_RE = re.compile(r"[a-z0-9]+")


@dataclass
class Chunk:
    source: str
    text: str


@dataclass
class IndexStore:
    chunks: list[Chunk]
    faiss_index: faiss.Index
    bm25: BM25Okapi
    embedder: SentenceTransformer
    loaded_from_disk: bool


def tokenize(text: str) -> list[str]:
    return TOKEN_RE.findall(text.lower())


def embed_texts(embedder: SentenceTransformer, texts: list[str]) -> np.ndarray:
    vectors = embedder.encode(texts, convert_to_numpy=True, normalize_embeddings=True)
    return np.asarray(vectors, dtype="float32")


def load_chunks(settings: Settings) -> list[Chunk]:
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=settings.chunk_size,
        chunk_overlap=settings.chunk_overlap,
    )
    chunks: list[Chunk] = []
    for path in sorted(settings.policies_dir.glob("*.md")):
        for text in splitter.split_text(path.read_text(encoding="utf-8")):
            chunks.append(Chunk(source=path.name, text=text))
    if not chunks:
        raise RuntimeError(f"No policy chunks found in {settings.policies_dir}")
    return chunks


def index_paths(data_dir: Path) -> dict[str, Path]:
    return {
        "chunks": data_dir / "chunks.json",
        "faiss": data_dir / "index.faiss",
        "bm25": data_dir / "bm25.pkl",
    }


def cache_is_fresh(settings: Settings) -> bool:
    paths = index_paths(settings.data_dir)
    if not all(path.exists() for path in paths.values()):
        return False
    saved_at = paths["chunks"].stat().st_mtime
    return all(
        path.stat().st_mtime <= saved_at
        for path in settings.policies_dir.glob("*.md")
    )


def save_index(settings: Settings, store: IndexStore) -> None:
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    paths = index_paths(settings.data_dir)
    paths["chunks"].write_text(
        json.dumps([asdict(chunk) for chunk in store.chunks], indent=2),
        encoding="utf-8",
    )
    faiss.write_index(store.faiss_index, str(paths["faiss"]))
    paths["bm25"].write_bytes(pickle.dumps(store.bm25))


def load_index(settings: Settings) -> IndexStore:
    paths = index_paths(settings.data_dir)
    chunks = [
        Chunk(**item)
        for item in json.loads(paths["chunks"].read_text(encoding="utf-8"))
    ]
    logger.info("Loaded saved indexes for %s chunks", len(chunks))
    return IndexStore(
        chunks=chunks,
        faiss_index=faiss.read_index(str(paths["faiss"])),
        bm25=pickle.loads(paths["bm25"].read_bytes()),
        embedder=SentenceTransformer(settings.embedding_model),
        loaded_from_disk=True,
    )


def build_index(settings: Settings) -> IndexStore:
    chunks = load_chunks(settings)
    embedder = SentenceTransformer(settings.embedding_model)
    vectors = embed_texts(embedder, [chunk.text for chunk in chunks])
    faiss_index = faiss.IndexFlatIP(vectors.shape[1])
    faiss_index.add(vectors)
    store = IndexStore(
        chunks=chunks,
        faiss_index=faiss_index,
        bm25=BM25Okapi([tokenize(chunk.text) for chunk in chunks]),
        embedder=embedder,
        loaded_from_disk=False,
    )
    save_index(settings, store)
    logger.info("Built indexes for %s chunks", len(chunks))
    return store


def ensure_index(settings: Settings) -> IndexStore:
    if cache_is_fresh(settings):
        return load_index(settings)
    return build_index(settings)
