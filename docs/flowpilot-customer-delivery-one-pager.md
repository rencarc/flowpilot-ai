# FlowPilot AI | Governed Request-to-Workflow Handoff

**Portfolio case study · Applied AI and workflow automation · Simulated policies and data**

## The operational problem

Internal requests often arrive as free text, while the next step depends on policy scope, missing details, and approval rules. Sending an unclear request straight to automation can produce the wrong outcome or leave no clear record of why it happened.

## The approach

FlowPilot turns a request into a structured case, retrieves relevant policy passages, and proposes a next step with source citations. Deterministic checks consider policy scope and explicit precedence metadata. The system asks for missing information when the answer depends on details such as worker type or work location. When two current rules conflict and no precedence is stated, it routes the case for human review instead of choosing a rule.

## Request-to-handoff flow

`Request → structured case → policy retrieval → scope and evidence checks → clarification / human review / answer → approved workflow handoff → execution record`

The Python demo exposes this analysis through a reviewer-authorized FastAPI endpoint. It combines Supabase pgvector semantic retrieval with PostgreSQL full-text retrieval using reciprocal-rank fusion. It returns a structured action, the selected policy excerpts, and source identifiers. The separate FlowPilot application includes reviewer controls, approved workflow templates, connector handoff, and audit history. AI proposals do not authorize execution; the workflow must be approved and matched before a run can be queued.

## How it was checked

I used 10 fixed cases against clearly labeled simulated policies: answerable questions, insufficient evidence, missing scope, explicit policy supersession, and unresolved policy conflicts. The initial Python run passed 8/10 action checks and 8/10 exact citation checks. Inspection found missing audience- and region-specific sources. I added a PostgreSQL full-text fallback, exposed retrieved candidate IDs for diagnosis, and increased the fused candidate limit so deterministic scope checks could compare the relevant rules.

On the unchanged cases, the rerun passed **10/10 actions, 10/10 exact citation sets, and 10/10 required-source retrieval checks, with zero execution errors**. Manual comparison found eight cited answers supported and two insufficient-evidence responses abstaining appropriately. One recommendation initially used an approval phrase not established by policy; I added a deterministic guardrail that replaces recommendations for insufficient-evidence cases and verified the corrected wording in a fresh run.

## Controls and current limits

The API requires an authenticated reviewer/admin session and uses workspace-scoped database calls. Evaluation policies are isolated in a simulated workspace. Results demonstrate a repeatable engineering workflow on a small fixture set; they do not establish production accuracy or customer impact. The Python API is an independent local demo, not deployed or connected to the Next.js application. External handoff capabilities in the main app are demonstrated with configured connectors or mock integrations, not a live customer system.

**Stack:** Python, FastAPI, TypeScript, Next.js, Supabase, PostgreSQL, pgvector, OpenAI API, REST APIs, webhooks.
