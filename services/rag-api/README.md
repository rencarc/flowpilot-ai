# FlowPilot Policy Analysis API

Independent FastAPI service for reviewer-authorized policy retrieval and analysis.

## Vercel deployment setup

The service is prepared as a separate Vercel project with this directory (`services/rag-api`) selected as its Root Directory. Vercel's Python framework preset reads `pyproject.toml` and loads `app.main:app`; `vercel.json` allows up to 60 seconds per request. Keep the existing Next.js Vercel project separate.

Configure these production variables in the new API project:

- `SUPABASE_URL`
- `SUPABASE_ANON_KEY`
- `OPENAI_API_KEY`
- `OPENAI_MODEL=gpt-4.1-mini`
- `OPENAI_EMBEDDING_MODEL=text-embedding-3-small`
- `RAG_MIN_SIMILARITY=0.2`
- `RAG_TOP_K=10`
- `RAG_CANDIDATE_K=12`

Do not set `SUPABASE_SERVICE_ROLE_KEY`, a reviewer access token, or a fixed workspace ID in the deployed service. Reviewer identity and workspace are supplied and checked per request. After deployment, verify `/health`, an unauthenticated `POST /analyze` (401), a valid reviewer request in the simulated workspace, and a mismatched workspace request (403). Do not advertise deployment until those checks pass.

## Local run

Requires Python 3.11+ and a Supabase test project with the policy-search migration applied.

```powershell
cd services/rag-api
# Use py -3.12 here when the launcher finds Python. In this workspace the
# installed interpreter is D:\python\python.exe and the launcher does not list it.
D:\python\python.exe -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
Copy-Item .env.example .env
uvicorn app.main:app --reload --port 8000
```

Local checks (run from this directory):

```powershell
python -m pytest tests -q
ruff check app tests
```

The current local unit/API suite has 12 passing tests. It checks health, missing-token rejection, workspace mismatch rejection, retrieval decisions, and the insufficient-evidence recommendation guardrail. These tests do not connect to Supabase or OpenAI.

Set Supabase URL, anon key, and OpenAI key in `.env`. Requests must include a reviewer/admin Supabase access token and `X-Workspace-ID`. The service uses the caller token for profile and RPC access; it does not use a service-role key.

## Isolated simulated fixture workspace

The repository's Supabase project has an isolated workspace named `FlowPilot RAG Eval (simulated policies)`. The migration `supabase/migrations/202612200001_policy_full_text_search.sql` is applied there, and `app.seed_fixtures` loads the ten simulated policies from `fixtures/rag-eval/policies.json` and generates `text-embedding-3-small` vectors. The seeder reads the project URL, `SUPABASE_SERVICE_ROLE_KEY`, and `OPENAI_API_KEY` from the root `.env.local`; never copy those values into this service's `.env`, source control, or an API request. It deletes only policies tagged `simulated_rag_eval` inside the named test workspace before reseeding.

```powershell
cd services/rag-api
.\.venv\Scripts\python.exe -m app.seed_fixtures
```

`POST /analyze` accepts `workspace_id`, `title`, `raw_request`, and optional `department`/`category`. `/health` is a liveness endpoint only.

## Regression runner

The test workspace ID is `aa755865-8dba-4927-b57e-e2a93b8935bb`. Get a short-lived access token without using the browser console:

```powershell
cd services/rag-api
.\.venv\Scripts\python.exe -m app.login_for_eval
```

Enter the FlowPilot reviewer/admin email and password when prompted. Password input is hidden, the password is not saved, and the helper verifies this account's role in the isolated workspace before saving its token to the ignored local `.env`.

Start the API in one terminal:

```powershell
cd services/rag-api
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

Run the evaluation from a second terminal:

```powershell
cd services/rag-api
.\.venv\Scripts\python.exe -m app.evaluate
```

The report is written to `../../docs/rag-evaluation/python-latest.json`. It uses the same checked-in case IDs, expected actions, and allowed citation IDs as the TypeScript suite, but is a separate Python/Postgres hybrid run. Execution errors are reported separately. Manual evidence-support review is recorded in `../../docs/rag-evaluation/python-manual-review.md`.

The service is an independent, undeployed demo and is not connected to the Next.js app. Local `/health` returned `{"status":"ok"}`; the API rejects requests without a token (401), and a workspace mismatch is rejected (403) by an automated route test. The authenticated 2026-12-21 run against the isolated simulated-policy workspace passed 10/10 fixed cases for action, exact citation set, and required-source retrieval, with zero execution errors. The initial Python run was 8/10 for actions and citations; see `../../docs/rag-evaluation/python-baseline-initial.json` and `../../docs/rag-evaluation/python-latest.json`. These are small simulated-policy results. Manual claim-to-citation support review is recorded in the project docs. The fused candidate limit is 10 so audience- and region-specific rules can reach deterministic scope checks. No cloud deployment or production URL has been verified.
