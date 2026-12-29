from fastapi import Depends, FastAPI, HTTPException

from .analysis import analyze
from .models import AnalyzeRequest, AnalyzeResponse
from .retrieval import retrieve_hybrid
from .security import ReviewerContext, reviewer_context

app = FastAPI(title="FlowPilot Policy Analysis API", version="0.1.0")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/analyze", response_model=AnalyzeResponse)
def analyze_request(
    request: AnalyzeRequest, context: ReviewerContext = Depends(reviewer_context)  # noqa: B008
) -> AnalyzeResponse:
    if request.workspace_id != context.workspace_id:
        raise HTTPException(status_code=403, detail="Workspace access denied.")
    query = "\n".join(
        filter(None, [request.title, request.raw_request, request.department, request.category])
    )
    try:
        retrieval = retrieve_hybrid(context.client, context.workspace_id, query)
        result = analyze(request, retrieval.citations)
        result.retrieval.update(
            {
                "semantic_count": retrieval.semantic_count,
                "keyword_count": retrieval.keyword_count,
                "citation_count": len(retrieval.citations),
                "candidate_source_ids": list(
                    dict.fromkeys(citation.source_id for citation in retrieval.citations)
                ),
                "candidates": [
                    {
                        "source_id": citation.source_id,
                        "semantic_rank": citation.semantic_rank,
                        "keyword_rank": citation.keyword_rank,
                        "similarity": citation.similarity,
                        "rrf_score": citation.rrf_score,
                    }
                    for citation in retrieval.citations
                ],
            }
        )
        return result
    except Exception as exc:
        raise HTTPException(status_code=502, detail="Policy analysis service failed.") from exc
