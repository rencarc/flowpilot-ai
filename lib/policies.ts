import { cache } from "react";
import { getCurrentUserContext } from "@/lib/cases";
import { createEmbedding } from "@/lib/embeddings";
import { governanceStandards } from "@/lib/governance-standards";
import { mapSemanticPolicyChunks, rankKeywordPolicyChunks, resolvePolicyEvidence, splitPolicyContent, type PolicyEvidenceAction, type PolicySearchResult } from "@/lib/policy-retrieval-core";
import type { CaseRecord } from "@/lib/supabase/types";

export interface PolicyRecord {
  id: string;
  workspace_id: string;
  title: string;
  description: string | null;
  source_type: string;
  source_url: string | null;
  created_by: string | null;
  archived_at: string | null;
  archived_by: string | null;
  created_at: string;
}

export interface PolicyChunkRecord {
  id: string;
  policy_id: string;
  workspace_id: string;
  chunk_index: number;
  content: string;
  metadata: Record<string, unknown>;
  created_at: string;
  policies?: { title: string; source_url: string | null } | Array<{ title: string; source_url: string | null }> | null;
}

export interface PolicyCitation {
  policy_id: string;
  policy_title: string;
  source_url: string | null;
  chunk_id: string;
  excerpt: string;
  score: number;
  source_kind: "governance_standard" | "workspace_policy";
  retrieval_mode?: "semantic_pgvector" | "keyword_dev";
  metadata?: Record<string, unknown>;
}

interface SemanticPolicyChunk {
  id: string;
  policy_id: string;
  workspace_id: string;
  chunk_index: number;
  content: string;
  metadata: Record<string, unknown>;
  created_at: string;
  similarity: number;
  policy_title: string;
  policy_source_url: string | null;
}

function citationSourceKind(input: { id?: string; policy_id?: string; policy_title?: string; policy_source_url?: string | null }): PolicyCitation["source_kind"] {
  const marker = `${input.id ?? ""} ${input.policy_id ?? ""} ${input.policy_title ?? ""} ${input.policy_source_url ?? ""}`.toLowerCase();

  if (
    marker.includes("governance-standard") ||
    marker.includes("eu ai act") ||
    marker.includes("gdpr") ||
    marker.includes("nist") ||
    marker.includes("iso/iec") ||
    marker.includes("eur-lex.europa.eu")
  ) {
    return "governance_standard";
  }

  return "workspace_policy";
}

export function isWorkspaceAuthoredPolicy(policy: Pick<PolicyRecord, "source_type">) {
  return policy.source_type === "manual" || policy.source_type === "url";
}

export { splitPolicyContent } from "@/lib/policy-retrieval-core";

function policyTitle(policy: PolicyChunkRecord["policies"]) {
  if (Array.isArray(policy)) {
    return policy[0]?.title ?? "Untitled policy";
  }

  return policy?.title ?? "Untitled policy";
}

function policySource(policy: PolicyChunkRecord["policies"]) {
  if (Array.isArray(policy)) {
    return policy[0]?.source_url ?? null;
  }

  return policy?.source_url ?? null;
}

function governanceStandardChunks(): PolicyChunkRecord[] {
  return governanceStandards.flatMap((standard, standardIndex) =>
    splitPolicyContent(standard.content).map((content, chunkIndex) => ({
      id: `governance-standard:${standardIndex}:${chunkIndex}`,
      policy_id: `governance-standard:${standardIndex}`,
      workspace_id: "governance-standards",
      chunk_index: chunkIndex,
      content,
      metadata: {
        source_kind: "governance_standard",
        retrieval_mode: "keyword_dev"
      },
      created_at: "",
      policies: {
        title: standard.title,
        source_url: standard.sourceUrl.startsWith("internal://") ? null : standard.sourceUrl
      }
    }))
  );
}

export const getVisiblePolicies = cache(async () => {
  const { supabase, user, profile } = await getCurrentUserContext();

  if (!user || !profile || profile.role === "requester") {
    return [];
  }

  const { data, error } = await supabase
    .from("policies")
    .select("*")
    .order("created_at", { ascending: false })
    .returns<PolicyRecord[]>();

  if (error) {
    console.error("Failed to load policies", error);
    return [];
  }

  return data.filter((policy) => !policy.archived_at);
});

export const getVisiblePolicyChunks = cache(async () => {
  const { supabase, user, profile } = await getCurrentUserContext();

  if (!user || !profile || profile.role === "requester") {
    return [];
  }

  const { data, error } = await supabase
    .from("policy_chunks")
    .select("id, policy_id, workspace_id, chunk_index, content, metadata, created_at, policies(title, source_url)")
    .order("created_at", { ascending: false })
    .returns<PolicyChunkRecord[]>();

  if (error) {
    console.error("Failed to load policy chunks", error);
    return [];
  }

  return data;
});

function retrievalQuery(item: CaseRecord) {
  return `${item.title}\n${item.raw_request}\n${item.department ?? ""}\n${item.category ?? ""}`;
}

async function retrieveSemanticPolicyChunks(item: CaseRecord, limit: number): Promise<PolicySearchResult[]> {
  const { supabase, user, profile } = await getCurrentUserContext();

  if (!user || !profile || profile.role === "requester") {
    return [];
  }

  const queryText = retrievalQuery(item);
  const embedding = await createEmbedding(queryText);
  const { data, error } = await supabase
    .rpc("match_policy_chunks", {
      query_embedding: embedding.vector,
      target_workspace_id: profile.workspace_id,
      match_count: Math.max(limit * 4, 12)
    })
    .returns<SemanticPolicyChunk[]>();

  if (error) {
    throw error;
  }

  const chunks = Array.isArray(data) ? (data as SemanticPolicyChunk[]) : [];

  return mapSemanticPolicyChunks(chunks.map((chunk) => ({
    ...chunk,
    title: chunk.policy_title,
    source_url: chunk.policy_source_url
  })), Math.max(limit * 4, 12));
}

function asCitations(chunks: PolicySearchResult[], retrievalMode: PolicyCitation["retrieval_mode"]): PolicyCitation[] {
  return chunks.map((chunk) => ({
      policy_id: chunk.policy_id,
      policy_title: chunk.title,
      source_url: chunk.source_url,
      chunk_id: chunk.id,
      excerpt: chunk.content.slice(0, 260),
      score: chunk.score,
      source_kind: citationSourceKind(chunk),
      retrieval_mode: retrievalMode,
      metadata: chunk.metadata
    }));
}

async function retrieveKeywordPolicyChunks(item: CaseRecord, limit: number): Promise<PolicySearchResult[]> {
  const chunks = [...governanceStandardChunks(), ...(await getVisiblePolicyChunks())];
  const ranked = rankKeywordPolicyChunks(
    `${item.title} ${item.raw_request} ${item.department ?? ""} ${item.category ?? ""}`,
    chunks.map((chunk) => ({
      id: chunk.id,
      policy_id: chunk.policy_id,
      title: policyTitle(chunk.policies),
      source_url: policySource(chunk.policies),
      content: chunk.content,
      metadata: chunk.metadata
    })),
    limit
  );

  return ranked;
}

export async function retrievePolicyEvidence(item: CaseRecord, limit = 3) {
  let retrieved: PolicySearchResult[] = [];
  let retrievalMode: PolicyCitation["retrieval_mode"] = "semantic_pgvector";
  try {
    retrieved = await retrieveSemanticPolicyChunks(item, limit);
  } catch (error) {
    console.error("Semantic policy retrieval failed; falling back to keyword retrieval", error);
  }

  const semanticDecision = resolvePolicyEvidence(retrievalQuery(item), retrieved);
  if (semanticDecision.results.length === 0) {
    retrieved = await retrieveKeywordPolicyChunks(item, Math.max(limit * 4, 12));
    retrievalMode = "keyword_dev";
  }

  const decision = resolvePolicyEvidence(retrievalQuery(item), retrieved);
  return {
    action: decision.action as PolicyEvidenceAction,
    reason: decision.reason,
    clarificationField: decision.clarificationField,
    citations: asCitations(decision.results.slice(0, limit), retrievalMode)
  };
}

export async function retrievePolicyCitations(item: CaseRecord, limit = 3): Promise<PolicyCitation[]> {
  return (await retrievePolicyEvidence(item, limit)).citations;
}
