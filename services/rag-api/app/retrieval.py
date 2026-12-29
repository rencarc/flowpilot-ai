from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

from openai import OpenAI
from supabase import Client

from .models import PolicyCitation
from .settings import settings


def _stable_source_id(row: dict[str, Any]) -> str:
    metadata = row.get("metadata") or {}
    return str(metadata.get("stable_source_id") or row.get("policy_id"))


def reciprocal_rank_fusion(
    semantic: Iterable[dict[str, Any]], keyword: Iterable[dict[str, Any]], *, k: int = 60
) -> list[dict[str, Any]]:
    merged: dict[str, dict[str, Any]] = {}
    for channel, rows in (("semantic", semantic), ("keyword", keyword)):
        for rank, row in enumerate(rows, start=1):
            chunk_id = str(row["id"])
            item = merged.setdefault(
                chunk_id,
                {**row, "semantic_rank": None, "keyword_rank": None, "rrf_score": 0.0},
            )
            item[f"{channel}_rank"] = rank
            item["rrf_score"] += 1.0 / (k + rank)
    return sorted(merged.values(), key=lambda item: (-item["rrf_score"], str(item["id"])))


@dataclass(frozen=True)
class HybridResults:
    citations: list[PolicyCitation]
    semantic_count: int
    keyword_count: int


def retrieve_hybrid(client: Client, workspace_id: str, query: str) -> HybridResults:
    openai = OpenAI(api_key=settings.openai_api_key)
    embedded = openai.embeddings.create(model=settings.openai_embedding_model, input=query)
    vector = embedded.data[0].embedding
    semantic = (
        client.rpc(
            "match_policy_chunks",
            {
                "query_embedding": vector,
                "target_workspace_id": workspace_id,
                "match_count": settings.rag_candidate_k,
            },
        )
        .execute()
        .data
        or []
    )
    keyword = (
        client.rpc(
            "search_policy_chunks_full_text",
            {
                "query_text": query,
                "target_workspace_id": workspace_id,
                "match_count": settings.rag_candidate_k,
            },
        )
        .execute()
        .data
        or []
    )
    semantic = [
        row
        for row in semantic
        if float(row.get("similarity") or 0) > settings.rag_min_similarity
    ]
    keyword = list(keyword)
    fused = reciprocal_rank_fusion(semantic, keyword)
    superseded_ids = {
        str(source_id)
        for row in fused
        for source_id in (row.get("metadata") or {}).get("supersedes", [])
    }
    fused = [
        row
        for row in fused
        if _stable_source_id(row) not in superseded_ids
        and (row.get("metadata") or {}).get("status") != "superseded"
    ][: settings.rag_top_k]
    citations = [
        PolicyCitation(
            source_id=_stable_source_id(row),
            policy_id=str(row["policy_id"]),
            chunk_id=str(row["id"]),
            title=str(row.get("policy_title") or "Untitled policy"),
            source_url=row.get("policy_source_url"),
            excerpt=str(row["content"]),
            metadata=row.get("metadata") or {},
            semantic_rank=row.get("semantic_rank"),
            keyword_rank=row.get("keyword_rank"),
            rrf_score=float(row["rrf_score"]),
            similarity=float(row["similarity"]) if row.get("similarity") is not None else None,
        )
        for row in fused
    ]
    return HybridResults(citations, len(semantic), len(keyword))
