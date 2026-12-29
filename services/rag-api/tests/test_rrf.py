from app.retrieval import reciprocal_rank_fusion


def row(chunk_id: str, title: str) -> dict[str, object]:
    return {"id": chunk_id, "policy_id": chunk_id, "content": title, "metadata": {}}


def test_rrf_rewards_chunks_found_by_both_retrievers() -> None:
    fused = reciprocal_rank_fusion(
        [row("shared", "shared"), row("semantic-only", "semantic")],
        [row("shared", "shared"), row("keyword-only", "keyword")],
    )
    assert fused[0]["id"] == "shared"
    assert fused[0]["semantic_rank"] == 1
    assert fused[0]["keyword_rank"] == 1


def test_rrf_keeps_unique_candidates_from_each_retriever() -> None:
    fused = reciprocal_rank_fusion(
        [row("semantic-only", "semantic")], [row("keyword-only", "keyword")]
    )
    assert {item["id"] for item in fused} == {"semantic-only", "keyword-only"}
