const EMBEDDING_MODEL = process.env.OPENAI_EMBEDDING_MODEL || "text-embedding-3-small";

function vectorLiteral(values: number[]) {
  return `[${values.map((value) => Number(value).toFixed(8)).join(",")}]`;
}

export async function createEmbeddings(inputs: string[]) {
  const apiKey = process.env.OPENAI_API_KEY;

  if (!apiKey) {
    throw new Error("Missing OPENAI_API_KEY.");
  }

  const response = await fetch("https://api.openai.com/v1/embeddings", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${apiKey}`
    },
    body: JSON.stringify({
      model: EMBEDDING_MODEL,
      input: inputs.map((input) => input.slice(0, 6000))
    })
  });

  if (!response.ok) {
    const errorText = await response.text();
    throw new Error(`OpenAI embedding failed: ${response.status} ${errorText.slice(0, 240)}`);
  }

  const json = (await response.json()) as { data?: Array<{ index?: number; embedding?: number[] }> };
  const embeddings = (json.data ?? [])
    .sort((left, right) => (left.index ?? 0) - (right.index ?? 0))
    .map((item) => item.embedding);

  if (embeddings.length !== inputs.length || embeddings.some((embedding) => !embedding || embedding.length !== 1536)) {
    throw new Error("OpenAI embedding response did not include all expected 1536-dimension vectors.");
  }

  return embeddings.map((embedding) => ({
    model: EMBEDDING_MODEL,
    values: embedding!,
    vector: vectorLiteral(embedding!)
  }));
}

export async function createEmbedding(input: string) {
  const [embedding] = await createEmbeddings([input]);
  return embedding;
}
