from __future__ import annotations

from backend.services.hybrid_search import HybridSearch, reciprocal_rank_fusion, _tokenize


def test_tokenize_normalizes():
    assert _tokenize("Hello, World!") == ["hello", "world"]
    assert _tokenize("Snake_Case-var") == ["snake_case", "var"]


def test_reciprocal_rank_fusion_favours_docs_ranked_by_both():
    vec = [("b", 0.9, {}), ("a", 0.7, {}), ("c", 0.5, {})]
    lex = [("b", 10.0, {}), ("a", 8.0, {}), ("d", 6.0, {})]
    fused = reciprocal_rank_fusion([vec, lex])
    ids = [e["id"] for e in fused]
    assert ids[0] == "b"  # present in both lists at high ranks
    assert "a" in ids and "c" in ids and "d" in ids
    # Per-retriever scores are preserved in metadata under "fusion".
    by_id = {e["id"]: e for e in fused}
    assert set(by_id["b"]["metadata"]["fusion"].keys()) == {0, 1}


def test_bm25_rank_returns_matching_chunks_first():
    chunks = [
        {"id": "1", "content": "load configuration from a file path", "metadata": {}},
        {"id": "2", "content": "the cat sat on the mat", "metadata": {}},
        {"id": "3", "content": "configuration loading is handled elsewhere", "metadata": {}},
    ]
    engine = HybridSearch(None, None)
    ranked = engine._bm25_rank("load configuration", chunks, top_k=5)
    assert ranked
    assert ranked[0][0] == "1"
    scores = {chunk_id: score for chunk_id, score, _ in ranked}
    assert scores["1"] > scores["2"]


def test_lexical_search_returns_ranked_results():
    import asyncio

    chunks = [
        {"id": "a", "content": "redis distributed rate limiting with token bucket", "metadata": {}},
        {"id": "b", "content": "unrelated markdown notes about cats", "metadata": {}},
        {"id": "c", "content": "more unrelated prose to grow the corpus", "metadata": {}},
    ]
    engine = HybridSearch(None, None)

    async def fake_load(repository_id):
        return chunks

    engine._load_chunks = fake_load  # type: ignore[assignment]

    results = asyncio.run(engine.lexical_search("redis rate limiting"))
    assert results[0]["id"] == "a"
    assert results[0]["score"] > 0
