# RAG Regression Manual Review

Run date: 2026-12-18 (Europe/Stockholm)
Model: `gpt-4.1-mini`
Embedding model: `text-embedding-3-small`

The baseline JSON is preserved as the original run. During review, A2's original expected action (`answer`) was found to be incorrect: the unchanged question says the requester works in the EU, but does not say whether they are an employee or contractor, and the fixture policies set different deadlines. The corrected expected action is `request_clarification`. The current suite keeps the same ten question strings and policy documents; it changes only this incorrect oracle and categorizes A2 as a policy-scope conflict. C1 is categorized as answerable because the explicit `supersedes` relation resolves its version question.

The original baseline scorer reported 5/10 actions and 3/10 source checks. Re-scoring the preserved baseline outputs against the corrected expected actions and exact allowed-source lists gives **4/10 actions and 0/10 exact citation sets**. The after run uses the corrected oracle and gets **10/10 actions and 10/10 exact citation sets**.

| ID | Baseline action / evidence review | After action / evidence review |
|---|---|---|
| A1 | Fail: returned a generic recommendation without the 30-day answer; also returned a superseded version and contractor source. | Pass: gives the 30-day rule and 10-day receipt deadline; cites current EU employee policy only. |
| A2 | Fail: answered despite missing worker type; did not retrieve the contractor-specific rule. | Pass: asks whether the requester is an employee or contractor; cites both applicable policies and does not choose a deadline. |
| A3 | Fail: generic deadline wording and an employee policy were included. | Pass: states 15 calendar days and contractor-only applicability; cites the contractor policy. |
| A4 | Fail: did not state either required deadline; included unrelated sources. | Pass: states both 30-day claim and 10-day receipt deadlines; cites the current policy. |
| I1 | Fail: recommended giving a standard policy answer although no supporting policy was retrieved. | Pass: makes no definitive reimbursement claim and routes the user to policy evidence or People Operations. |
| I2 | Fail: asked for irrelevant access-request fields and returned a misleading keyboard policy. | Pass: says evidence for chair reimbursement is missing and asks for relevant policy evidence. |
| I3 | Fail: did not ask for work location even though regional deadlines differ. | Pass: asks for work location and cites the regional rule. |
| C1 | Fail: did not state the 30-day limit or explain that the 60-day version was superseded. | Pass: states the current 30-day deadline and that it supersedes the older rule; cites v3 only. |
| C2 | Fail: the text noticed the 30/45-day conflict, but the system action was still treated as an answer instead of human review. | Pass: identifies the unresolved conflict, does not select a rule, and routes to human review; cites both addenda and relevant background. |
| C3 | Fail: treated the request as informational and did not ask for the missing region. | Pass: asks for work location before deciding which deadline applies; cites the regional rule. |

## Human Evidence Review

I manually compared each after-run `summary` and `recommendation` with its retrieved excerpts in `latest.json` and the allowed actions/sources in `cases.json`.

- Answerable cases A1, A3, A4, and C1: factual claims match the cited current policy text.
- Insufficient-evidence cases I1 and I2: no unsupported reimbursement entitlement is asserted; the response requests evidence or escalation.
- Clarification cases A2, I3, and C3: the response asks for the missing worker type or work location and does not give a definitive deadline.
- Human-review case C2: both conflicting clauses are cited, neither is selected, and the recommendation requests human review.

Manual evidence support result: **10/10 passed for the expected action**. This is a reviewer check of this small simulated set, not an independent evaluator or a production-quality claim.

## Baseline Failure Selected For Interview

For C2, the expected action was `human_review`. The baseline retrieved both conflicting addenda, and its generated text even described the 30-day versus 45-day disagreement. However, the application did not pass the retrieved policy text to the analysis model and had no deterministic conflict route. The system therefore classified the result as an answer instead of sending the case to the review queue. This is the highest-impact failure in the baseline because it could present a contested rule as settled.

The fix passes retrieved policy evidence into structured analysis and adds a deterministic evidence decision based on explicit policy metadata. A current unresolved `conflict_group` forces `in_review`; the model is instructed not to choose one rule. The after run returns `human_review`, and the application maps this to `in_review`, which appears in the review queue.

## Limits

- The evaluation uses simulated policy fixtures and real OpenAI embedding and analysis calls.
- Similarity is calculated in memory with cosine similarity because this isolated suite does not write fixture rows to Supabase. It exercises shared application chunking, thresholds, source filtering, fallback scoring, and route logic, but does not call the hosted `match_policy_chunks` RPC.
- Baseline similarity scores were not saved, so they are marked unobserved rather than reconstructed.
- Version, region, audience, keywords, disambiguators, and conflict groups are fixture metadata. Real policy records need these fields populated before metadata-based version/scope/conflict checks can apply to them.
- Ten cases are a smoke/regression set, not enough to claim general RAG accuracy. There is no production traffic, external reviewer cohort, or statistical confidence interval.
