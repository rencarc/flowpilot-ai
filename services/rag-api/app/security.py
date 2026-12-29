from dataclasses import dataclass

from fastapi import Header, HTTPException
from supabase import Client, create_client

from .settings import settings


@dataclass(frozen=True)
class ReviewerContext:
    user_id: str
    workspace_id: str
    role: str
    client: Client


def reviewer_context(
    authorization: str | None = Header(default=None),
    workspace_id: str | None = Header(default=None, alias="X-Workspace-ID"),
) -> ReviewerContext:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="A Supabase access token is required.")
    token = authorization.removeprefix("Bearer ").strip()
    if not workspace_id:
        raise HTTPException(status_code=400, detail="X-Workspace-ID is required.")
    client = create_client(settings.supabase_url, settings.supabase_anon_key)
    try:
        user_response = client.auth.get_user(token)
        user = user_response.user
        if user is None:
            raise ValueError("No authenticated user was returned.")
        client.postgrest.auth(token)
        profile_result = (
            client.table("profiles")
            .select("user_id,workspace_id,role")
            .eq("user_id", user.id)
            .eq("workspace_id", workspace_id)
            .maybe_single()
            .execute()
        )
        profile = profile_result.data
    except Exception as exc:
        raise HTTPException(status_code=401, detail="The Supabase session is invalid.") from exc
    if not profile or profile.get("role") not in {"reviewer", "admin"}:
        raise HTTPException(status_code=403, detail="Reviewer or admin access is required.")
    return ReviewerContext(
        user_id=user.id,
        workspace_id=profile["workspace_id"],
        role=profile["role"],
        client=client,
    )
