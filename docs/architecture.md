# FlowPilot AI Architecture

## Core Idea

FlowPilot AI separates AI reasoning from production execution.

AI can structure messy requests, classify risk, retrieve policy evidence, detect missing information, and recommend next actions. It cannot approve high-risk work or execute production workflows by itself.

## System Flow

```text
requester intake
-> persisted case
-> OpenAI structured output
-> policy retrieval with pgvector RAG
-> risk and missing-info gates
-> reviewer/admin decision
-> approved workflow template match
-> backend connector execution
-> audit logs and Langfuse traces
```

## Runtime Architecture

The production-facing demo application and the experimental Python API are separate services. The Python API is not called by the Next.js app and is not deployed yet.

```mermaid
flowchart LR
  U[Requester / reviewer / admin] --> WEB[Next.js + TypeScript]
  WEB --> AUTH[Supabase Auth]
  WEB --> DB[(PostgreSQL + RLS)]
  WEB --> AI[OpenAI structured analysis]
  WEB --> RET[TypeScript policy retrieval]
  RET --> VEC[pgvector semantic search]
  RET --> FTS[Postgres keyword fallback]
  VEC --> DB
  FTS --> DB
  AI --> CASE[Validated case + citations]
  RET --> CASE
  CASE --> GATE{Risk, evidence, completeness}
  GATE -->|High risk / incomplete / conflict| REVIEW[Human review]
  GATE -->|Eligible low-risk| MATCH[Approved template match]
  REVIEW --> MATCH
  MATCH --> RUN[Authorized workflow run]
  RUN --> CONNECTOR[Backend connector]
  CONNECTOR --> EXT[Make / custom webhook / mock API]
  WEB --> AUDIT[(Audit logs)]
  RUN --> AUDIT

  subgraph Experimental independent Python API
    CLIENT[Reviewer/admin request] --> API[FastAPI POST /analyze]
    API --> AUTH2[Supabase token + role check]
    API --> HYBRID[pgvector + Postgres full-text + RRF]
    HYBRID --> DB2[(Workspace-scoped policy data)]
    HYBRID --> PYAI[OpenAI analysis]
    PYAI --> RESP[Action + citations + retrieval trace]
  end
```

The Python API uses the caller's Supabase token for role and workspace-scoped access. Its regression fixture workspace is isolated from business data. A local test checks that a mismatched workspace is rejected; this does not establish a deployed security posture.

## AI Touchpoints

AI is used in controlled places:

- Structured analysis: turns the raw request into summary, case type, risk level, missing information, and next-step recommendation.
- Embeddings for retrieval: converts case and policy text into vectors so related policy chunks can be found.
- Policy-grounded reasoning: uses retrieved citations to explain risk and missing information.
- Workflow recommendation: recommends an approved workflow template when one matches.
- Workflow proposal drafting: drafts a non-executable proposal when no approved template fits.

AI is not the execution engine. It does not approve high-risk requests and it does not call production connectors directly.

## Risk Paths

High-risk path:

```text
case created
-> AI analysis and RAG
-> missing information or risk gates
-> reviewer/admin decision
-> approved workflow template
-> backend connector execution
```

Low-risk path:

```text
case created
-> AI analysis and RAG
-> no missing information
-> approved workflow template match
-> faster handoff path with audit logs
```

The product principle is that low-risk work can move faster, but high-risk work must pass a human gate.

## Main Boundaries

- Database boundary: Supabase RLS limits requester, reviewer, and admin access.
- AI boundary: model output is schema-constrained and validated before state changes.
- Review boundary: high-risk or incomplete cases must pass human review.
- Execution boundary: only backend server actions can run connector handoffs.
- Secret boundary: connectors store `env:` references; raw secrets stay in Vercel or `.env.local`.

## Why This Architecture

FlowPilot is not a chatbot because it persists cases, validates AI output, attaches policy citations, records decisions, and blocks unsafe handoffs.

FlowPilot is not a ticket system because it adds risk classification, policy retrieval, missing-info detection, and controlled workflow execution before a request becomes operational work.

FlowPilot is not an n8n/Zapier clone because it decides whether execution should be allowed. Automation tools execute workflows; FlowPilot governs the intake and approval layer before execution.

Google Sheets in the Make demo is only a visible downstream system. It proves that a governed handoff actually reached an external destination, but the product is the policy-aware control layer before that destination.

## Failure Handling

- Missing OpenAI credits: case stays usable; AI analysis shows a clear error.
- Invalid AI output: case is marked `ai_output_invalid` and audit logs capture the failure.
- Missing policy evidence: case cannot move directly to handoff.
- Missing required fields: case enters `needs_info`.
- Connector failure: execution attempt stores status, latency, response, and failure reason.
- Duplicate execution: idempotency key prevents unsafe repeated handoffs.

## Interview Wording

> I designed FlowPilot around a governance boundary: AI can accelerate triage and recommendations, but authorization and execution remain deterministic. Supabase RLS protects workspace data, structured output validation treats AI as untrusted input, reviewers approve high-risk work, and backend-only connectors perform the final handoff with auditability.
