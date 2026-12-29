import json
import os
from datetime import UTC, datetime
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[3]
CASES_PATH = ROOT / "fixtures" / "rag-eval" / "cases.json"
OUTPUT_PATH = ROOT / "docs" / "rag-evaluation" / "python-latest.json"


def load_local_env() -> None:
    env_path = ROOT / "services" / "rag-api" / ".env"
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8-sig").splitlines():
        if not line.strip() or line.lstrip().startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


def main() -> int:
    load_local_env()
    base_url = os.environ.get("FLOWPILOT_API_URL", "http://127.0.0.1:8000").rstrip("/")
    access_token = os.environ.get("SUPABASE_ACCESS_TOKEN")
    workspace_id = os.environ.get("SUPABASE_WORKSPACE_ID")
    if not access_token or not workspace_id:
        raise SystemExit("Set SUPABASE_ACCESS_TOKEN and SUPABASE_WORKSPACE_ID for a test reviewer.")

    cases = json.loads(CASES_PATH.read_text(encoding="utf-8"))
    results: list[dict[str, object]] = []
    with httpx.Client(timeout=90.0) as client:
        for case in cases:
            try:
                response = client.post(
                    f"{base_url}/analyze",
                    headers={
                        "Authorization": f"Bearer {access_token}",
                        "X-Workspace-ID": workspace_id,
                    },
                    json={
                        "workspace_id": workspace_id,
                        "title": case["title"],
                        "raw_request": case["raw_request"],
                        "department": case.get("department"),
                    },
                )
                response.raise_for_status()
                output = response.json()
                final_citation_ids = [
                    item["source_id"] for item in output.get("citations", [])
                ]
                retrieval = output.get("retrieval", {})
                candidates = retrieval.get("candidate_source_ids")
                retrieved_source_ids = list(candidates) if isinstance(candidates, list) else None
                allowed = set(case["allowed_sources"])
                actual_citations = set(final_citation_ids)
                required = set(case["required_sources"])
                forbidden = set(case["forbidden_sources"])
                retrieved = set(retrieved_source_ids or [])
                wrongly_cited_forbidden = sorted(forbidden & actual_citations)
                retrieval_correct = retrieved_source_ids is not None and required <= retrieved
                result = {
                    "id": case["id"],
                    "category": case["category"],
                    "question": case["raw_request"],
                    "expected_action": case["expected_action"],
                    "actual_action": output["action"],
                    "action_correct": output["action"] == case["expected_action"],
                    "retrieved_source_ids": retrieved_source_ids,
                    "retrieval_sources_observed": retrieved_source_ids is not None,
                    "required_sources_retrieved": sorted(required & retrieved),
                    "required_sources_missing_from_retrieval": sorted(required - retrieved),
                    "forbidden_sources_retrieved": sorted(forbidden & retrieved),
                    "forbidden_sources_cited": wrongly_cited_forbidden,
                    "retrieval_correct": retrieval_correct,
                    "required_sources_missing_from_citations": sorted(
                        required - actual_citations
                    ),
                    "unexpected_citations": sorted(actual_citations - allowed),
                    "final_citation_ids": final_citation_ids,
                    "citation_ids_correct": actual_citations == allowed,
                    "retrieved_evidence": output.get("citations", []),
                    "retrieved_candidates": retrieval.get("candidates", []),
                    "retrieval": retrieval,
                    "model_output": {
                        "summary": output.get("summary"),
                        "recommendation": output.get("recommendation"),
                        "risk_level": output.get("risk_level"),
                        "missing_information": output.get("missing_information", []),
                        "conflict_detected": output.get("conflict_detected", False),
                    },
                    "evidence_support_manual_review": "pending",
                }
            except Exception as exc:  # noqa: BLE001 - record per-case transport/API execution errors
                result = {
                    "id": case["id"],
                    "category": case["category"],
                    "expected_action": case["expected_action"],
                    "actual_action": "execution_error",
                    "action_correct": False,
                    "citation_ids_correct": False,
                    "retrieval_sources_observed": False,
                    "retrieval_correct": False,
                    "execution_error": str(exc)[:300],
                }
            results.append(result)
            status = (
                "PASS"
                if result.get("action_correct")
                and result.get("citation_ids_correct")
                and not result.get("forbidden_sources_cited")
                and result.get("retrieval_correct")
                else "FAIL"
            )
            print(f"{case['id']} {status} action={result['actual_action']}")

    action_passes = sum(item.get("action_correct") is True for item in results)
    citation_passes = sum(item.get("citation_ids_correct") is True for item in results)
    retrieval_checked = [
        item for item in results if item.get("retrieval_sources_observed") is True
    ]
    required_retrieval_passes = sum(item.get("retrieval_correct") is True for item in retrieval_checked)
    errors = sum(item.get("actual_action") == "execution_error" for item in results)
    report = {
        "suite": "flowpilot-rag-regression-v1-python-hybrid",
        "run_at": datetime.now(UTC).isoformat(),
        "api_url": base_url,
        "analysis_model": os.environ.get("OPENAI_MODEL", "gpt-4.1-mini"),
        "embedding_model": os.environ.get("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small"),
        "retrieval": "Supabase pgvector + Postgres full-text, reciprocal rank fusion",
        "summary": {
            "action_correct": action_passes,
            "citation_ids_correct": citation_passes,
            "retrieval_sources_observed": len(retrieval_checked),
            "required_sources_retrieved": required_retrieval_passes,
            "overall_cases_passed": sum(
                item.get("action_correct") is True
                and item.get("citation_ids_correct") is True
                and not item.get("forbidden_sources_cited")
                and item.get("retrieval_correct") is True
                for item in results
            ),
            "execution_errors": errors,
            "evidence_support_pending_manual_review": len(results),
        },
        "cases": results,
    }
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(
        f"Summary: actions {action_passes}/{len(results)}; "
        f"exact citation sets {citation_passes}/{len(results)}; execution errors {errors}."
    )
    print(f"Saved {OUTPUT_PATH.relative_to(ROOT)}")
    overall_passes = report["summary"]["overall_cases_passed"]
    return 1 if errors or overall_passes != len(results) else 0


if __name__ == "__main__":
    raise SystemExit(main())
