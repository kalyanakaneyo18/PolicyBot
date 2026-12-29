import pytest

from backend.app.config import load_settings
from backend.app.ingest import ensure_index
from backend.app.retrieve import LOG_PATH, retrieve


@pytest.fixture(scope="module")
def settings():
    patch = pytest.MonkeyPatch()
    patch.setenv("GROQ_API_KEY", "test-key")
    patch.setenv("GROQ_MODEL", "openai/gpt-oss-20b")
    loaded = load_settings()
    yield loaded
    patch.undo()


@pytest.fixture(scope="module")
def store(settings):
    return ensure_index(settings)


def test_annual_leave_retrieves_12(store, settings) -> None:
    chunks = retrieve(store, settings, "annual leave days")
    assert any("12" in chunk.text for chunk in chunks)


def test_sick_leave_retrieves_21(store, settings) -> None:
    chunks = retrieve(store, settings, "sick leave days")
    assert any("21" in chunk.text for chunk in chunks)


def test_retrieve_log_lists_scores(store, settings) -> None:
    if LOG_PATH.exists():
        LOG_PATH.unlink()
    retrieve(store, settings, "annual leave days")
    text = LOG_PATH.read_text(encoding="utf-8")
    assert "### BM25" in text
    assert "### Cosine" in text
    assert "### RRF" in text
    assert "| Rank | Source | Score |" in text
    assert "Weak retrieval:" in text
    assert "Chunk:" in text
    assert text.count("Chunk:") >= 25
    assert "12 days of paid annual leave" in text


def test_restart_loads_saved_indexes(settings) -> None:
    first = ensure_index(settings)
    second = ensure_index(settings)
    assert first.chunks
    assert second.loaded_from_disk is True
    assert len(second.chunks) == len(first.chunks)
