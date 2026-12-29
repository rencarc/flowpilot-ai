# Python RAG manual evidence review

Reviewed against the final run in `python-latest.json` and the simulated source text in `fixtures/rag-eval/policies.json` on 2026-12-21. This review checks whether answer claims are supported by the cited excerpts. It is a small fixture review, not a production accuracy assessment.

| Case | Review | Finding |
|---|---|---|
| A1 | Supported | The 30-day claim deadline and 10-day receipt deadline both appear in the cited current EU employee policy. |
| A2 | Supported | The cited employee and contractor policies support the 30-day and 15-day deadlines; asking for worker type is appropriate. The output repeats `worker_type` in its missing-information list, a minor quality issue. |
| A3 | Supported | The cited contractor policy states a 15-day deadline and applies to contractors. |
| A4 | Supported | Both the 30-day overall claim deadline and 10-day receipt deadline match the cited policy. |
| I1 | Appropriate abstention | No policy is cited. The answer says evidence is insufficient and recommends checking the official policy. |
| I2 | Corrected and verified | The initial run said reimbursement could not be approved, which no cited policy established. The analysis layer now replaces recommendations for all `insufficient_evidence` cases with neutral wording. The final rerun says to check the official policy or contact its owner to determine eligibility; it makes no approval claim. |
| I3 | Supported | The cited regional rule gives different EU and US deadlines and says work location is needed. The answer asks for that location. |
| C1 | Supported | The current v3 policy states 30 days and explicitly supersedes the older 60-day rule. The day-45 conclusion follows from that rule. |
| C2 | Supported | Both current addenda are cited and state 30 vs. 45 days. No precedence rule appears in the excerpts; routing to a human reviewer is appropriate. |
| C3 | Supported | The cited regional rule gives different EU and US deadlines and requires work location. The answer asks for location without deciding whether day 40 is allowed. |

## Result

- 8 cited answers supported by their excerpts.
- 2 insufficient-evidence responses appropriately abstain in the final run.
- The I2 approval overstatement was removed by a deterministic recommendation guardrail and verified in a fresh 10-case API run.
- No unsupported policy or approval claim remains in the reviewed final outputs. A2 still repeats `worker_type` in its missing-information list, a minor output-quality issue.

The final report records 8 supported cited answers and 2 appropriate abstentions, with no pending manual evidence checks. The duplicate `worker_type` item in A2 is a minor output-quality issue, not a policy-grounding failure.
