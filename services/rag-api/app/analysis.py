import json
import re

from openai import OpenAI

from .models import Action, AnalyzeRequest, AnalyzeResponse, PolicyCitation
from .settings import settings


def _action_for_evidence(
    request: AnalyzeRequest, citations: list[PolicyCitation]
) -> tuple[list[PolicyCitation], Action, bool, str | None]:
    if not citations:
        return [], "insufficient_evidence", False, None

    query = (
        f"{request.title} {request.raw_request} {request.department or ''} "
        f"{request.category or ''}"
    ).casefold()
    terms = set(re.findall(r"[a-z0-9]{3,}", query))
    requested_audience = next(
        (value for value in ("employee", "contractor") if re.search(rf"\b{value}\b", query)), None
    )
    requested_region = "eu" if re.search(r"\b(eu|european union|europe)\b", query) else None
    if not requested_region and re.search(r"\b(us|usa|united states)\b", query):
        requested_region = "us"

    superseded = {
        str(source_id).casefold()
        for citation in citations
        for source_id in citation.metadata.get("supersedes", [])
    }
    regional_overview = any(
        citation.metadata.get("topic") == "regional_travel"
        and {
            part.strip().casefold()
            for part in str(citation.metadata.get("region", "")).replace(",", " ").split()
        }
        >= {"eu", "us"}
        for citation in citations
    )
    has_specific_region = requested_region and any(
        {
            part.strip().casefold()
            for part in str(citation.metadata.get("region", "")).replace(",", " ").split()
        }
        == {requested_region}
        for citation in citations
    )

    applicable: list[PolicyCitation] = []
    for citation in citations:
        metadata = citation.metadata
        if metadata.get("status") == "superseded" or citation.source_id.casefold() in superseded:
            continue
        audiences = {
            part.strip().casefold()
            for part in str(metadata.get("audience", "")).split(",")
        }
        regions = {
            part.strip().casefold()
            for part in str(metadata.get("region", "")).replace(",", " ").split()
        }
        if (
            requested_audience
            and audiences
            and "all" not in audiences
            and requested_audience not in audiences
        ):
            continue
        if (
            requested_region
            and regions
            and "global" not in regions
            and requested_region not in regions
        ):
            continue
        if (
            regional_overview
            and not requested_region
            and len(regions) == 1
            and regions <= {"eu", "us"}
        ):
            continue
        if has_specific_region and requested_region and len(regions) > 1:
            continue
        keywords = {str(value).casefold() for value in metadata.get("keywords", [])}
        relevant_keywords = keywords - {"policy", "expense", "reimbursement", "business"}
        if relevant_keywords and not relevant_keywords.intersection(terms):
            continue
        disambiguators = {str(value).casefold() for value in metadata.get("disambiguators", [])}
        if disambiguators and not disambiguators.intersection(terms):
            continue
        applicable.append(citation)

    conflict_groups: dict[str, set[str]] = {}
    for citation in applicable:
        metadata = citation.metadata
        if metadata.get("status", "current") != "current":
            continue
        group = metadata.get("conflict_group")
        if group and not metadata.get("precedence"):
            conflict_groups.setdefault(str(group), set()).add(citation.source_id)
    if any(len(sources) > 1 for sources in conflict_groups.values()):
        return applicable, "human_review", True, None

    regional_rules: dict[str, set[str]] = {}
    audience_rules: dict[str, set[str]] = {}
    for citation in applicable:
        topic = str(citation.metadata.get("topic") or "")
        regions = {
            part.strip().casefold()
            for part in str(citation.metadata.get("region", "")).replace(",", " ").split()
        }
        audiences = {
            part.strip().casefold()
            for part in str(citation.metadata.get("audience", "")).split(",")
        }
        if topic and audiences:
            audience_rules.setdefault(topic, set()).update(audiences)
        if topic and regions and "global" not in regions:
            regional_rules.setdefault(topic, set()).update(regions)

    missing_region = not requested_region and any(
        {"eu", "us"} <= values for values in regional_rules.values()
    )
    missing_audience = not requested_audience and any(
        {"employee", "contractor"} <= values for values in audience_rules.values()
    )
    if missing_region:
        return applicable, "request_clarification", False, "work_location"
    if missing_audience:
        return applicable, "request_clarification", False, "worker_type"
    if not applicable:
        return [], "insufficient_evidence", False, None
    return applicable, "answer", False, None


def analyze(request: AnalyzeRequest, citations: list[PolicyCitation]) -> AnalyzeResponse:
    citations, action, conflict, clarification_field = _action_for_evidence(request, citations)
    openai = OpenAI(api_key=settings.openai_api_key)
    evidence = "\n".join(
        f"[{citation.source_id}] {citation.title}: {citation.excerpt}" for citation in citations
    ) or "No policy evidence was retrieved."
    control_instruction = {
        "answer": "Answer only from the cited policy evidence.",
        "request_clarification": (
            f"Do not give a definitive policy answer. Ask for {clarification_field}."
        ),
        "human_review": (
            "Do not choose between conflicting policy rules. "
            "Explain that a human reviewer must resolve them."
        ),
        "insufficient_evidence": (
            "Do not infer a policy answer or an approval outcome. State that evidence is "
            "insufficient. Do not say a request can or cannot be approved unless the supplied "
            "policy excerpt explicitly says so. Recommend checking the official policy."
        ),
    }[action]
    response = openai.chat.completions.create(
        model=settings.openai_model,
        temperature=0,
        response_format={"type": "json_object"},
        messages=[
            {
                "role": "system",
                "content": (
                    "Analyze an internal business request using only the supplied policy evidence. "
                    "Do not invent policy rules or claim a policy supports a fact "
                    "unless its excerpt does. "
                    "If evidence is absent, state that it is insufficient. "
                    "Return JSON with summary, "
                    "risk_level (low|medium|high), missing_information (string array), "
                    "and recommendation. "
                    f"Required decision: {control_instruction}"
                ),
            },
            {
                "role": "user",
                "content": (
                    f"Title: {request.title}\nDepartment: {request.department or ''}\n"
                    f"Request: {request.raw_request}\nEvidence:\n{evidence}"
                ),
            },
        ],
    )
    output = json.loads(response.choices[0].message.content or "{}")
    missing_information = [str(value) for value in output.get("missing_information", [])]
    recommendation = str(output.get("recommendation", ""))
    if action == "insufficient_evidence":
        recommendation = (
            "Check the relevant official policy or contact its owner to determine eligibility."
        )
    if clarification_field and clarification_field not in missing_information:
        missing_information.append(clarification_field)
    return AnalyzeResponse(
        summary=str(output.get("summary", "")),
        risk_level=output.get("risk_level", "medium"),
        missing_information=missing_information,
        recommendation=recommendation,
        action=action,
        clarification_field=clarification_field,
        conflict_detected=conflict,
        citations=citations,
        retrieval={"strategy": "rrf"},
    )
