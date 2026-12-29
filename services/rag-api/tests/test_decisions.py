from types import SimpleNamespace

from app.analysis import _action_for_evidence, analyze
from app.models import AnalyzeRequest, PolicyCitation


def citation(source_id: str, **metadata: object) -> PolicyCitation:
    return PolicyCitation(
        source_id=source_id,
        policy_id=source_id,
        chunk_id=f"chunk-{source_id}",
        title=source_id,
        source_url=None,
        excerpt="Simulated clause text.",
        metadata=metadata,
        semantic_rank=1,
        keyword_rank=None,
        rrf_score=1 / 61,
    )


def request(text: str) -> AnalyzeRequest:
    return AnalyzeRequest(workspace_id="workspace-test", title="Policy question", raw_request=text)


def test_missing_evidence_is_insufficient() -> None:
    assert _action_for_evidence(request("What is the rule?"), [])[1:] == (
        "insufficient_evidence",
        False,
        None,
    )


def test_insufficient_evidence_recommendation_cannot_assert_approval_outcome(monkeypatch) -> None:
    class FakeCompletions:
        @staticmethod
        def create(**_: object) -> object:
            message = SimpleNamespace(
                content=(
                    '{"summary":"Evidence is insufficient.","risk_level":"low",'
                    '"missing_information":[],"recommendation":"This cannot be approved."}'
                )
            )
            return SimpleNamespace(choices=[SimpleNamespace(message=message)])

    class FakeOpenAI:
        def __init__(self, **_: object) -> None:
            self.chat = type("Chat", (), {"completions": FakeCompletions()})()

    monkeypatch.setattr("app.analysis.OpenAI", FakeOpenAI)
    result = analyze(request("Can I get reimbursed for a chair?"), [])
    assert result.action == "insufficient_evidence"
    assert result.recommendation == (
        "Check the relevant official policy or contact its owner to determine eligibility."
    )


def test_unresolved_current_conflict_routes_to_human() -> None:
    citations = [
        citation("rule-a", status="current", conflict_group="travel"),
        citation("rule-b", status="current", conflict_group="travel"),
    ]
    assert _action_for_evidence(request("Which rule applies?"), citations)[1:] == (
        "human_review",
        True,
        None,
    )


def test_missing_region_routes_to_clarification() -> None:
    citations = [
        citation(
            "regional",
            status="current",
            region="EU,US",
            audience="employee",
            topic="regional_travel",
        )
    ]
    assert _action_for_evidence(request("How many days do I have?"), citations)[1:] == (
        "request_clarification",
        False,
        "work_location",
    )


def test_missing_worker_type_routes_to_clarification() -> None:
    citations = [
        citation("employee", status="current", region="EU", audience="employee", topic="travel"),
        citation("contractor", status="current", region="EU", audience="contractor", topic="travel"),
    ]
    assert _action_for_evidence(
        request("I work in the EU. What is my deadline?"), citations
    )[1:] == ("request_clarification", False, "worker_type")


def test_explicit_scope_allows_answer() -> None:
    citations = [citation("employee", status="current", region="EU", audience="employee")]
    assert _action_for_evidence(
        request("I am an EU employee. What is my deadline?"), citations
    )[1:] == ("answer", False, None)


def test_disambiguator_removes_similar_but_wrong_policy() -> None:
    citations = [
        citation(
            "EXPENSE-HOME-OFFICE-2026",
            status="current",
            region="global",
            audience="employee",
            topic="home_office",
            keywords=["ergonomic", "equipment"],
            disambiguators=["keyboard"],
        )
    ]
    applicable, action, _, _ = _action_for_evidence(
        request("Can I get reimbursed for an ergonomic office chair?"), citations
    )
    assert applicable == []
    assert action == "insufficient_evidence"
