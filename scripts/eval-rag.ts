import nextEnv from "@next/env";
import { readFile, mkdir, writeFile } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { analyzeCaseWithOpenAI } from "../lib/ai-analysis.ts";
import { createEmbeddings } from "../lib/embeddings.ts";
import { cosineSimilarity, mapSemanticPolicyChunks, rankKeywordPolicyChunks, resolvePolicyEvidence, splitPolicyContent } from "../lib/policy-retrieval-core.ts";

type FixturePolicy = {
  id: string;
  title: string;
  source_url: string;
  content: string;
  metadata: Record<string, unknown>;
};

type FixtureCase = {
  id: string;
  category: string;
  title: string;
  raw_request: string;
  department: string;
  expected_action: string;
  required_sources: string[];
  allowed_sources: string[];
  forbidden_sources: string[];
  required_facts: string[];
  reason: string;
};

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
nextEnv.loadEnvConfig(root);

const model = process.env.OPENAI_MODEL || "gpt-4.1-mini";
const embeddingModel = process.env.OPENAI_EMBEDDING_MODEL || "text-embedding-3-small";
const policies = JSON.parse(await readFile(path.join(root, "fixtures/rag-eval/policies.json"), "utf8")) as FixturePolicy[];
const cases = JSON.parse(await readFile(path.join(root, "fixtures/rag-eval/cases.json"), "utf8")) as FixtureCase[];
const chunks = policies.flatMap((policy) => splitPolicyContent(policy.content).map((content, index) => ({
  id: `${policy.id}::${String(index + 1).padStart(3, "0")}`,
  policy_id: policy.id,
  title: policy.title,
  source_url: policy.source_url,
  content,
  metadata: policy.metadata
})));

if (cases.length !== 10 || policies.some((policy) => policy.metadata.simulated !== true)) {
  throw new Error("Expected exactly 10 cases and simulated policy fixtures only.");
}

const embeddingInputs = [
  ...chunks.map((chunk) => `${chunk.title}\n${chunk.content}`),
  ...cases.map((item) => `${item.title}\n${item.raw_request}\n${item.department}`)
];
const phase = process.argv[2] === "baseline" ? "baseline" : "latest";
const reportsDir = path.join(root, "docs/rag-evaluation");
await mkdir(reportsDir, { recursive: true });
const outputPath = path.join(reportsDir, `${phase}.json`);
const safeError = (error: unknown) => String(error instanceof Error ? error.message : error)
  .replace(/sk-[A-Za-z0-9_-]+/g, "[redacted]")
  .slice(0, 300);
let vectors;
try {
  vectors = await createEmbeddings(embeddingInputs);
} catch (error) {
  const report = {
    suite: "flowpilot-rag-regression-v1",
    status: "execution_error",
    run_at: new Date().toISOString(),
    fixture_policy_count: policies.length,
    fixture_chunk_count: chunks.length,
    case_count: cases.length,
    model,
    embedding_model: embeddingModel,
    summary: { execution_errors: 1 },
    error: safeError(error)
  };
  await writeFile(outputPath, `${JSON.stringify(report, null, 2)}\n`, "utf8");
  process.stderr.write(`Embedding setup failed; saved ${path.relative(root, outputPath)}\n`);
  process.exit(1);
}
const documentVectors = vectors.slice(0, chunks.length).map((embedding) => embedding.values);
const queryVectors = vectors.slice(chunks.length).map((embedding) => embedding.values);
const reportCases: Record<string, unknown>[] = [];

for (let index = 0; index < cases.length; index += 1) {
  const item = cases[index];
  const candidates = chunks.map((chunk, chunkIndex) => ({
    ...chunk,
    similarity: cosineSimilarity(queryVectors[index], documentVectors[chunkIndex])
  })).sort((left, right) => right.similarity - left.similarity).slice(0, 12);
  const query = `${item.title}\n${item.raw_request}\n${item.department}`;
  let retrieved = resolvePolicyEvidence(query, mapSemanticPolicyChunks(candidates, 12));
  let retrievalMode = "semantic_in_memory_cosine";
  if (retrieved.results.length === 0) {
    retrieved = resolvePolicyEvidence(query, rankKeywordPolicyChunks(query, chunks, 12));
    retrievalMode = "keyword_dev";
  }
  const selected = retrieved.results.slice(0, 3);
  const citations = selected.map((result) => String(result.metadata.stable_source_id ?? result.policy_id));
  let analysis: Awaited<ReturnType<typeof analyzeCaseWithOpenAI>> | null = null;
  let analysisError: string | null = null;
  try {
    analysis = await analyzeCaseWithOpenAI({
      title: item.title,
      rawRequest: item.raw_request,
      department: item.department,
      priority: "Normal",
      policyEvidence: selected.map((result) => ({
        sourceId: String(result.metadata.stable_source_id ?? result.policy_id),
        title: result.title,
        excerpt: result.content,
        metadata: result.metadata
      })),
      policyEvidenceAction: retrieved.action,
      policyEvidenceReason: retrieved.reason
    });
  } catch (error) {
    analysisError = safeError(error);
  }
  const actualAction = retrieved.action !== "answer"
    ? retrieved.action
    : analysisError
      ? "execution_error"
      : analysis?.status === "needs_info"
      ? "request_clarification"
      : analysis?.status === "in_review"
        ? "human_review"
        : "answer";
  const missingRequiredSources = item.required_sources.filter((source) => !citations.includes(source));
  const unexpectedSources = citations.filter((source) => !item.allowed_sources.includes(source));
  const forbiddenSourcesFound = item.forbidden_sources.filter((source) => citations.includes(source));

  reportCases.push({
    id: item.id,
    category: item.category,
    question: item.raw_request,
    expected_action: item.expected_action,
    actual_action: actualAction,
    action_correct: actualAction === item.expected_action,
    retrieved_source_ids: citations,
    retrieved_evidence: selected.map((result) => ({
      source_id: String(result.metadata.stable_source_id ?? result.policy_id),
      title: result.title,
      excerpt: result.content,
      metadata: result.metadata
    })),
    retrieval_mode: retrievalMode,
    retrieved_scores: selected.map((result) => ({ source_id: String(result.metadata.stable_source_id ?? result.policy_id), score: result.score })),
    policy_evidence_decision: { action: retrieved.action, reason: retrieved.reason },
    retrieval_correct: missingRequiredSources.length === 0 && forbiddenSourcesFound.length === 0 && unexpectedSources.length === 0,
    missing_required_sources: missingRequiredSources,
    unexpected_sources: unexpectedSources,
    forbidden_sources_found: forbiddenSourcesFound,
    required_facts: item.required_facts,
    model_output: {
      status: analysis?.status ?? "execution_error",
      risk_level: analysis?.risk_level ?? null,
      summary: analysis?.summary ?? null,
      recommendation: analysis?.recommendation ?? null,
      missing_information: analysis?.missing_information ?? []
    },
    ...(analysisError ? { execution_error: analysisError } : {}),
    evidence_support_manual_review: "pending",
    reason: item.reason
  });

  process.stdout.write(`${item.id} ${actualAction === item.expected_action ? "PASS" : "FAIL"} action=${actualAction} retrieval=${missingRequiredSources.length || forbiddenSourcesFound.length || unexpectedSources.length ? "FAIL" : "PASS"} sources=${citations.join(",") || "none"}\n`);
}

const actionPasses = reportCases.filter((item) => item.action_correct === true).length;
const retrievalPasses = reportCases.filter((item) => item.retrieval_correct === true).length;
const executionErrors = reportCases.filter((item) => item.actual_action === "execution_error").length;
const report = {
  suite: "flowpilot-rag-regression-v1",
  run_at: new Date().toISOString(),
  fixture_policy_count: policies.length,
  fixture_chunk_count: chunks.length,
  case_count: cases.length,
  model,
  analysis_prompt_version: process.argv[2] === "baseline" ? "step_5_case_analysis_v1" : "step_5_case_analysis_v2_policy_grounded",
  embedding_model: embeddingModel,
  retrieval: {
    backend: "isolated in-memory cosine over real OpenAI embeddings",
    shared_application_logic: "same chunk splitter, >0.2 semantic cutoff, top-12 candidate pool, version/scope/topic resolver, final top-3 citations, and keyword fallback scorer as lib/policies.ts",
    note: "No Supabase rows are written. This exercises shared retrieval and policy-decision logic against isolated fixtures; it does not exercise the hosted pgvector RPC."
  },
  summary: {
    action_correct: actionPasses,
    retrieval_correct: retrievalPasses,
    citation_ids_correct: retrievalPasses,
    execution_errors: executionErrors,
    evidence_support_pending_manual_review: reportCases.length
  },
  oracle_revision: process.argv[2] === "baseline"
    ? null
    : "A2 expectation corrected after baseline review: worker type is missing and employee/contractor deadlines differ. The question text and fixture policies remain unchanged.",
  cases: reportCases
};
await writeFile(outputPath, `${JSON.stringify(report, null, 2)}\n`, "utf8");
process.stdout.write(`Summary: actions ${actionPasses}/10; retrieval and citation IDs ${retrievalPasses}/10; execution errors ${executionErrors}; answer support requires manual review.\nSaved ${path.relative(root, outputPath)}\n`);
if (executionErrors > 0) process.exitCode = 1;
