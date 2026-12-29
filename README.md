# FlowPilot AI

**Live demo:** [flowpilot-ai-eta.vercel.app](https://flowpilot-ai-eta.vercel.app) · **Architecture:** [docs/architecture.md](docs/architecture.md) · **Customer case study:** [one-page overview](docs/flowpilot-customer-delivery-one-pager.md)

FlowPilot AI is a governed AI intake and workflow handoff platform for internal business operations.

It turns unclear employee and operations requests into structured, policy-aware, auditable cases. AI can structure, classify, retrieve policy context, and recommend next steps, but it cannot approve high-risk work or execute unapproved production workflows.

## Product Flow

```text
raw request
-> structured AI output
-> policy retrieval and citations
-> risk classification
-> missing information detection
-> human review
-> approved workflow template
-> backend connector execution
-> audit and observability
```

## Current Implementation

- Next.js App Router, TypeScript, and Tailwind CSS
- Supabase Auth with workspace profiles and role-based access
- Supabase RLS for requester, reviewer, and admin boundaries
- Persisted cases, policy documents, policy chunks, audit logs, AI traces, workflow templates, workflow runs, and execution attempts
- Server-side OpenAI structured output path with application validation
- Semantic pgvector policy retrieval with source citations and keyword fallback
- Human review decisions for approve, reject, and request-more-info flows
- Admin lifecycle controls for case archive, case trash, policy archive, and workflow template enable/disable
- Governed workflow template matching and AI proposal conversion
- Backend-only connector adapter execution with mock, custom webhook, and Slack webhook support
- Lightweight `env:` secret references with idempotency, retry, failure tracking, cancellation, and audit logs
- Observability dashboard for audit logs, AI traces, RAG evaluation samples, and optional Langfuse trace export

## Role Model

- `requester`: submits cases and tracks their own case progress
- `reviewer`: analyzes cases, requests missing information, and approves or rejects review items
- `admin`: manages policies, governance standards, workflow templates, connectors, execution settings, and AI traces

## Safety Boundary

AI is intentionally separated from production execution.

AI can:

- classify risk
- summarize and structure messy requests
- detect missing fields
- retrieve policy evidence
- recommend workflow templates
- draft workflow template proposals

AI cannot:

- approve high-risk requests
- bypass human review
- execute unapproved workflows
- call production connectors from the browser
- store connector secrets in frontend code
- advance invalid structured output

## Local Setup

Create `.env.local` from `.env.example`:

```text
NEXT_PUBLIC_SUPABASE_URL=
NEXT_PUBLIC_SUPABASE_ANON_KEY=
NEXT_PUBLIC_APP_URL=http://localhost:4173
SUPABASE_SERVICE_ROLE_KEY=
OPENAI_API_KEY=
LANGFUSE_PUBLIC_KEY=
LANGFUSE_SECRET_KEY=
LANGFUSE_HOST=https://cloud.langfuse.com
SLACK_WEBHOOK_URL=
MAKE_WEBHOOK_API_KEY=
```

`OPENAI_API_KEY` is only required for real AI analysis. Langfuse variables are optional and the app works with local Supabase audit logs when they are blank.

Run locally:

```powershell
npm install
npm run dev
```

Open:

```text
http://localhost:4173
```

Useful checks:

```powershell
npm run typecheck
npm run lint
npm run build
```

## Supabase

Apply the schema in Supabase SQL Editor:

```text
supabase/migrations/202608280001_initial_schema.sql
```

Then apply later migrations in order, including:

```text
supabase/migrations/202608300001_policy_rls_refinement.sql
supabase/migrations/202608310001_policy_vector_search.sql
supabase/migrations/202609040001_case_validity_windows.sql
supabase/migrations/202609040002_policy_archive.sql
```

Do not commit `.env.local`. The service role key is server-only and must never be exposed to browser code.

## Connectors

Connector execution runs on the backend. The app currently supports:

- `mock_internal_api`: local demo adapter for success and failure paths
- `custom_webhook`: generic HTTP POST adapter for webhook.site, n8n, Make, or Power Automate HTTP triggers
- `make`: Make custom webhook adapter for the real automation demo
- `slack`: Slack Incoming Webhook adapter

Recommended demo setup:

```text
FlowPilot AI -> Make webhook -> Google Sheets row -> Discord notification
```

Create a Make scenario with a Custom webhook trigger, then add Google Sheets and Discord modules. In FlowPilot Settings, create:

```text
type = make
endpoint_url = https://hook...make.com/...
auth_type = none
secret_ref = empty
```

If you enable Make API key authentication, store the key in Vercel as `MAKE_WEBHOOK_API_KEY` and create the connector with:

```text
auth_type = api_key_header
secret_ref = env:MAKE_WEBHOOK_API_KEY
```

For Slack, put the real webhook URL in `.env.local` or Vercel:

```text
SLACK_WEBHOOK_URL=https://hooks.slack.com/services/...
```

Then create a Slack connector with:

```text
type = slack
secret_ref = env:SLACK_WEBHOOK_URL
auth_type = none
```

The database stores only the `env:` reference. The real secret stays in backend environment variables.

## RAG Evaluation

The repository includes a repeatable 10-case policy regression suite. All policies are clearly marked simulated fixtures and stay isolated from Supabase business data. The cases cover answerable questions, insufficient evidence, missing scope, explicit policy supersession, and unresolved conflicts.

Run the current suite with:

```powershell
npm run eval:rag
```

To save a fresh baseline or a named latest run:

```powershell
npm run eval:rag -- baseline
npm run eval:rag -- latest
```

The command uses the configured OpenAI embedding and analysis models. It calls the shared policy chunking, semantic threshold, version/scope resolver, keyword fallback, and structured analysis logic. For isolation, fixture vectors are ranked in memory with cosine similarity; the command does not write policies or cases to Supabase and does not call the hosted pgvector RPC. The result records each expected/actual action, source IDs, citation-set correctness, retrieved excerpts, model output, model settings, and run time. Setup or model-call failures are recorded as `execution_error`, separate from policy behavior failures. Evidence support is reviewed separately against the fixture text.

Fixtures and results:

- Simulated policies: `fixtures/rag-eval/policies.json` (`simulated: true`, stable source IDs, region, audience, version, supersession, and conflict metadata)
- Fixed questions and expected actions: `fixtures/rag-eval/cases.json`
- Original baseline: `docs/rag-evaluation/baseline.json`
- Corrected-oracle re-score and manual evidence review: `docs/rag-evaluation/manual-review.md`
- After run: `docs/rag-evaluation/latest.json`

### TypeScript In-Memory RAG Results (2026-12-18)

Both runs used `gpt-4.1-mini` and `text-embedding-3-small` with the same ten question strings and fixture documents. The after run used the policy-grounded prompt version `step_5_case_analysis_v2_policy_grounded`.

- Baseline's original expected-action annotations scored 5/10 actions and 3/10 source checks.
- Manual review found A2's expected action was incorrectly labeled `answer`: the question does not identify the requester as an employee or contractor, while the policies have different deadlines. The question and policy text were kept unchanged; the correct action is `request_clarification`.
- Re-scoring the preserved baseline against the corrected action and exact allowed-source annotations gives 4/10 actions and 0/10 exact citation sets.
- After the fix, the corrected suite scored 10/10 actions and 10/10 exact citation sets. Manual comparison of model outputs to cited fixture text passed 10/10 expected outcomes.

These are historical results from the TypeScript in-memory runner. They are separate from the Python FastAPI/Postgres hybrid run below and should not be read as a single cross-implementation before/after experiment.

The selected baseline failure was C2. The system retrieved two current policies that specify 30 and 45 days, but did not route the case to human review. The analysis model did not receive retrieved policy evidence, and the application had no conflict-aware route. The fix passes policy excerpts and evidence decisions into structured analysis, filters explicit version and applicability metadata, and routes unresolved `conflict_group` evidence to `in_review`. C2 now cites both conflicting addenda, does not select a rule, and appears in the review queue.

The evaluation uses simulated data and a small case set. Baseline similarity scores were not captured. The in-memory ranking exercises shared application retrieval logic but does not validate Supabase's hosted pgvector RPC, RLS, or production policy ingestion. Metadata-based scope and conflict decisions require those metadata fields to be populated on real policy chunks. These results are a regression demonstration, not a general accuracy or production-performance claim.

## Experimental Python RAG API

An independent FastAPI service lives under `services/rag-api`. It authenticates reviewer/admin Supabase sessions, calls workspace-scoped vector and full-text RPCs, fuses the results with reciprocal rank fusion, and returns policy-grounded structured analysis. It is not connected to the Next.js application and is not deployed.

The concise customer-delivery case study is in `docs/flowpilot-customer-delivery-one-pager.md`.
The architecture diagram is in `docs/architecture.md`; the timed recording script and shot list are in `docs/flowpilot-demo-video-script.md`. The evidence-based completion audit is in `docs/final-project-status-audit.md`.

The full-text RPC migration is `supabase/migrations/202612200001_policy_full_text_search.sql`. It has been applied to the Supabase project. A separate workspace named `FlowPilot RAG Eval (simulated policies)` has been created and populated with the ten checked-in simulated policies and OpenAI embeddings. The seeding helper is `services/rag-api/app/seed_fixtures.py`; it reads credentials from local environment files and uses the service key only for fixture setup.

### Regression evaluation (2026-12-21)

Run the same fixed cases against the authenticated local API with `cd services/rag-api` and `\.venv\Scripts\python.exe -m app.evaluate`. The suite reads the case definitions from `fixtures/rag-eval/cases.json`; the simulated policies are seeded into the isolated `FlowPilot RAG Eval (simulated policies)` workspace. Reports are saved to `docs/rag-evaluation/python-latest.json`. The original run is preserved in `docs/rag-evaluation/python-baseline-initial.json`.

| Run | Correct actions | Exact citation sets | Required sources retrieved | Execution errors | Overall |
|---|---:|---:|---:|---:|---:|
| Initial Python baseline | 8/10 | 8/10 | Not observed by the initial runner | 0 | 8/10 on its recorded action/citation checks |
| After hybrid retrieval fix | 10/10 | 10/10 | 10/10 | 0 | 10/10 |

The baseline exposed two real failures: A2 answered without the contractor rule needed to identify the missing worker type; C3 used general regional material without citing the explicit work-location rule. The first runner did not expose raw retrieval candidates, so its baseline cannot establish whether a missing citation was never retrieved or was retrieved and dropped. After adding candidate-source trace fields, the evidence showed that both required sources were absent from the returned candidate set. The fix added an OR-based PostgreSQL full-text fallback alongside strict search and pgvector, retained reciprocal-rank fusion, and raised the fused candidate limit to 10 before deterministic scope filtering. The unchanged 10 cases then passed action, exact citation-set, and required-source checks. No test expectations were changed.

All policies and questions in this evaluation are simulated. The sample is small and does not establish production accuracy or performance. Manual claim-to-evidence review is recorded in `docs/rag-evaluation/python-manual-review.md`: 8 cited answers are supported and 2 insufficient-evidence responses abstain appropriately. An unsupported approval phrase found in I2 was replaced with a neutral evidence-check recommendation and verified in the final rerun. The Python service remains an independent, undeployed demo and is not connected to the Next.js app. Python unit tests and Ruff are also run locally; Docker is not required.

## Demo Script

For a full production demo validation path, see:

```text
docs/project-pitch.md
docs/interview-talk-track-bilingual.md
docs/demo-script.md
docs/qa-checklist.md
docs/architecture.md
docs/interview-notes.md
docs/make-integration-guide.md
docs/google-sheets-mapping.md
docs/flowpilot-make-google-sheets-template.csv
```

1. Sign in as a requester and create a new case from `/new-request`.
2. Show that the case is persisted and visible in `/cases`.
3. Sign in as reviewer or admin and run AI analysis from the case detail page.
4. Show risk classification, missing information, policy citations, and audit events.
5. Request more information or approve the case from `/review`.
6. Match or create a governed workflow template from `/workflows`.
7. Create a workflow run only after approval.
8. Execute the run through a mock connector or configured webhook.
9. Show execution attempts, retry/cancel behavior, and audit logs.
10. Open `/audit` to explain observability, AI traces, failure signals, and RAG evaluation samples.

## Interview Wording

The key architecture decision is to separate AI reasoning from workflow execution. FlowPilot AI lets AI structure messy requests, classify risk, retrieve policy evidence, and propose next steps. But execution is governed by deterministic validation, role-based access, human review, approved workflow templates, backend-only connectors, and audit logs.

This makes the system different from a generic chatbot or automation tool: AI assists the decision process, while the platform controls authorization, handoff, execution, and traceability.

The Make and Google Sheets demo is intentionally small. It proves that approved workflow runs can leave FlowPilot and reach an external automation system. The product value is the governance layer before that handoff: policy evidence, risk gates, human review, approved templates, backend connector execution, and audit logs.
