"""Seed the isolated workspace with the checked-in simulated RAG policies."""

import json
import os
from pathlib import Path

from openai import OpenAI
from supabase import create_client

ROOT = Path(__file__).resolve().parents[3]
POLICIES_PATH = ROOT / "fixtures" / "rag-eval" / "policies.json"
WORKSPACE_NAME = "FlowPilot RAG Eval (simulated policies)"


def main() -> None:
    values: dict[str, str] = {}
    for path in (ROOT / ".env.local", ROOT / "services" / "rag-api" / ".env"):
        if path.exists():
            for line in path.read_text(encoding="utf-8-sig").splitlines():
                if line.strip() and not line.lstrip().startswith("#") and "=" in line:
                    key, value = line.split("=", 1)
                    values[key.strip()] = value.strip().strip("\"'")
    url = (
        os.environ.get("NEXT_PUBLIC_SUPABASE_URL")
        or values.get("NEXT_PUBLIC_SUPABASE_URL")
        or values.get("SUPABASE_URL")
    )
    service_key = os.environ.get("SUPABASE_SERVICE_ROLE_KEY") or values.get(
        "SUPABASE_SERVICE_ROLE_KEY"
    )
    openai_key = os.environ.get("OPENAI_API_KEY") or values.get("OPENAI_API_KEY")
    if not url or not service_key or not openai_key:
        raise RuntimeError("Supabase and OpenAI credentials are required in local env files.")
    model = os.environ.get("OPENAI_EMBEDDING_MODEL") or values.get(
        "OPENAI_EMBEDDING_MODEL", "text-embedding-3-small"
    )
    client = create_client(url, service_key)
    openai = OpenAI(api_key=openai_key)

    workspace_result = (
        client.table("workspaces").select("id").eq("name", WORKSPACE_NAME).execute()
    )
    if len(workspace_result.data) != 1:
        raise RuntimeError("Expected exactly one isolated RAG evaluation workspace.")
    workspace_id = workspace_result.data[0]["id"]
    fixtures = json.loads(POLICIES_PATH.read_text(encoding="utf-8"))

    existing = (
        client.table("policies")
        .select("id")
        .eq("workspace_id", workspace_id)
        .eq("source_type", "simulated_rag_eval")
        .execute()
        .data
    )
    for row in existing:
        (
            client.table("policies")
            .delete()
            .eq("id", row["id"])
            .eq("workspace_id", workspace_id)
            .execute()
        )

    embedded = openai.embeddings.create(
        model=model,
        input=[policy["content"] for policy in fixtures],
    )
    for policy, item in zip(fixtures, embedded.data, strict=True):
        saved = (
            client.table("policies")
            .insert(
                {
                    "workspace_id": workspace_id,
                    "title": policy["title"],
                    "description": policy["content"],
                    "source_type": "simulated_rag_eval",
                    "source_url": policy["source_url"],
                }
            )
            .execute()
            .data[0]
        )
        vector = "[" + ",".join(str(value) for value in item.embedding) + "]"
        client.table("policy_chunks").insert(
            {
                "policy_id": saved["id"],
                "workspace_id": workspace_id,
                "chunk_index": 0,
                "content": policy["content"],
                "embedding": vector,
                "metadata": policy["metadata"],
            }
        ).execute()

    print(f"Seeded {len(fixtures)} simulated policies into isolated workspace {workspace_id}.")
    print(f"Embedding model: {model}")


if __name__ == "__main__":
    main()
