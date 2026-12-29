export interface PolicySearchDocument {
  id: string;
  policy_id: string;
  title: string;
  source_url: string | null;
  content: string;
  metadata: Record<string, unknown>;
}

export interface PolicySearchResult extends PolicySearchDocument {
  score: number;
}

export type PolicyEvidenceAction = "answer" | "insufficient_evidence" | "request_clarification" | "human_review";

const STOP_WORDS = new Set([
  "the", "and", "for", "with", "from", "that", "this", "before", "after", "needs", "need", "request", "access", "temporary", "please", "because", "into", "onto", "to", "of", "in", "on", "a", "an", "is", "are"
]);

export function splitPolicyContent(content: string) {
  const normalized = content.replace(/\r\n/g, "\n").trim();
  const paragraphs = normalized.split(/\n{2,}/).map((part) => part.trim()).filter(Boolean);

  if (paragraphs.length > 1) {
    return paragraphs;
  }

  return normalized.match(/[\s\S]{1,900}(?:\s+|$)/g)?.map((part) => part.trim()).filter(Boolean) ?? [];
}

function keywordsFor(value: string) {
  return Array.from(new Set(value.toLowerCase().match(/[a-z0-9]{3,}/g)?.filter((word) => !STOP_WORDS.has(word)) ?? []));
}

export function rankKeywordPolicyChunks(query: string, documents: PolicySearchDocument[], limit: number): PolicySearchResult[] {
  const queryTerms = keywordsFor(query);
  if (queryTerms.length === 0) return [];

  return documents
    .map((document) => {
      const documentTerms = new Set(keywordsFor(`${document.title} ${document.content}`));
      return { ...document, score: queryTerms.reduce((score, term) => score + Number(documentTerms.has(term)), 0) };
    })
    .filter((document) => document.score > 0)
    .sort((left, right) => right.score - left.score)
    .slice(0, limit);
}

export function mapSemanticPolicyChunks<T extends PolicySearchDocument>(
  chunks: Array<T & { similarity: number }>,
  limit: number
): PolicySearchResult[] {
  return chunks
    .filter((chunk) => chunk.similarity > 0.2)
    .slice(0, limit)
    .map((chunk) => ({ ...chunk, score: Math.round(chunk.similarity * 1000) / 1000 }));
}

export function cosineSimilarity(left: number[], right: number[]) {
  if (left.length !== right.length || left.length === 0) return 0;
  let dot = 0;
  let leftNorm = 0;
  let rightNorm = 0;
  for (let index = 0; index < left.length; index += 1) {
    dot += left[index] * right[index];
    leftNorm += left[index] ** 2;
    rightNorm += right[index] ** 2;
  }
  return leftNorm && rightNorm ? dot / (Math.sqrt(leftNorm) * Math.sqrt(rightNorm)) : 0;
}

function metadataStrings(value: unknown) {
  if (typeof value === "string") return [value.toLowerCase()];
  if (Array.isArray(value)) return value.filter((item): item is string => typeof item === "string").map((item) => item.toLowerCase());
  return [];
}

function queryTerms(value: string) {
  return new Set(value.toLowerCase().match(/[a-z0-9]{3,}/g) ?? []);
}

export function resolvePolicyEvidence(query: string, searchResults: PolicySearchResult[]) {
  const queryLower = query.toLowerCase();
  const requestedAudience = /\bcontractor\b/.test(queryLower) ? "contractor" : /\bemployee\b/.test(queryLower) ? "employee" : null;
  const requestedRegion = /\b(eu|european union|europe)\b/.test(queryLower)
    ? "eu"
    : /\b(us|usa|united states)\b/.test(queryLower)
      ? "us"
      : null;
  const superseded = new Set<string>();
  for (const result of searchResults) {
    for (const id of metadataStrings(result.metadata.supersedes)) superseded.add(id);
  }
  const hasRegionalOverview = searchResults.some((result) => {
    const regions = metadataStrings(result.metadata.region).flatMap((region) => region.split(/[ ,]+/));
    return regions.includes("eu") && regions.includes("us") && result.metadata.topic === "regional_travel";
  });
  const hasSpecificRuleForRequestedRegion = requestedRegion && searchResults.some((result) => {
    const regions = metadataStrings(result.metadata.region).flatMap((region) => region.split(/[ ,]+/));
    return regions.length === 1 && regions.includes(requestedRegion);
  });

  const applicable = searchResults.filter((result) => {
    const metadata = result.metadata;
    const sourceId = String(metadata.stable_source_id ?? result.policy_id).toLowerCase();
    if (metadata.status === "superseded" || superseded.has(sourceId)) return false;

    const audiences = metadataStrings(metadata.audience);
    if (requestedAudience && audiences.length && !audiences.includes(requestedAudience)) return false;

    const regions = metadataStrings(metadata.region);
    if (requestedRegion && regions.length && !regions.some((region) => region === "global" || region.split(/[ ,]+/).includes(requestedRegion))) return false;
    const normalizedRegions = regions.flatMap((region) => region.split(/[ ,]+/));
    if (hasRegionalOverview && !requestedRegion && normalizedRegions.length === 1 && ["eu", "us"].includes(normalizedRegions[0])) return false;
    if (hasSpecificRuleForRequestedRegion && requestedRegion && normalizedRegions.length > 1) return false;

    const tags = metadataStrings(metadata.keywords);
    if (tags.length) {
      const terms = queryTerms(query);
      const specificTerms = tags.filter((tag) => !["policy", "expense", "reimbursement", "business"].includes(tag));
      if (specificTerms.length && !specificTerms.some((tag) => terms.has(tag))) return false;
    }
    const disambiguators = metadataStrings(metadata.disambiguators);
    if (disambiguators.length && !disambiguators.some((tag) => queryTerms(query).has(tag))) return false;
    return true;
  });

  const conflictGroups = new Map<string, PolicySearchResult[]>();
  for (const result of applicable) {
    const group = result.metadata.conflict_group;
    if (typeof group !== "string" || !group) continue;
    conflictGroups.set(group, [...(conflictGroups.get(group) ?? []), result]);
  }
  const hasUnresolvedConflict = Array.from(conflictGroups.values()).some((group) => group.length > 1 && !group.some((item) => item.metadata.precedence));

  const regionalRules = new Map<string, Set<string>>();
  const audienceRules = new Map<string, Set<string>>();
  for (const result of applicable) {
    const topic = typeof result.metadata.topic === "string" ? result.metadata.topic : "";
    const regions = metadataStrings(result.metadata.region).flatMap((region) => region.split(/[ ,]+/));
    const audiences = metadataStrings(result.metadata.audience);
    if (topic && audiences.length) {
      const set = audienceRules.get(topic) ?? new Set<string>();
      for (const audience of audiences) set.add(audience);
      audienceRules.set(topic, set);
    }
    if (!topic || !regions.length || regions.includes("global")) continue;
    const set = regionalRules.get(topic) ?? new Set<string>();
    for (const region of regions) set.add(region);
    regionalRules.set(topic, set);
  }
  const missingRegionForDivergentRules = !requestedRegion && Array.from(regionalRules.values()).some((regions) => regions.has("eu") && regions.has("us"));
  const missingAudienceForDivergentRules = !requestedAudience && Array.from(audienceRules.values()).some((audiences) => audiences.has("employee") && audiences.has("contractor"));

  const action: PolicyEvidenceAction = hasUnresolvedConflict
    ? "human_review"
    : missingRegionForDivergentRules
      ? "request_clarification"
      : missingAudienceForDivergentRules
        ? "request_clarification"
      : applicable.length === 0
        ? "insufficient_evidence"
        : "answer";
  const reason = hasUnresolvedConflict
    ? "Multiple current applicable policy sources share an unresolved conflict group."
    : missingRegionForDivergentRules
      ? "Applicable policy deadlines vary by region, but the request does not specify a region."
      : missingAudienceForDivergentRules
        ? "Applicable policy rules vary by audience, but the request does not say whether the requester is an employee or contractor."
      : applicable.length === 0
        ? "No applicable policy evidence survived version, scope, and topic checks."
        : "Applicable policy evidence is available.";

  const clarificationField = missingRegionForDivergentRules
    ? "work location or applicable policy scope"
    : missingAudienceForDivergentRules
      ? "employee or contractor status"
      : null;

  return { action, reason, clarificationField, results: applicable };
}
