"""Sign in locally and store a verified short-lived test token in ignored .env."""

from getpass import getpass
from pathlib import Path

from supabase import create_client

ROOT = Path(__file__).resolve().parents[3]
ENV_PATH = ROOT / "services" / "rag-api" / ".env"


def read_env() -> dict[str, str]:
    values: dict[str, str] = {}
    for line in ENV_PATH.read_text(encoding="utf-8-sig").splitlines():
        if not line.strip() or line.lstrip().startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip("\"'")
    return values


def main() -> None:
    values = read_env()
    url = values.get("SUPABASE_URL")
    anon_key = values.get("SUPABASE_ANON_KEY")
    workspace_id = values.get("SUPABASE_WORKSPACE_ID")
    if not url or not anon_key or not workspace_id:
        raise SystemExit("The local .env needs Supabase URL, anon key, and test workspace ID.")

    email = input("FlowPilot reviewer/admin email: ").strip()
    password = getpass("FlowPilot password (input is hidden): ")
    client = create_client(url, anon_key)
    try:
        response = client.auth.sign_in_with_password({"email": email, "password": password})
    except Exception as exc:
        raise SystemExit("Supabase sign-in failed. Check the email/password and try again.") from exc

    if not response.user or not response.session:
        raise SystemExit("Supabase did not return a signed-in user session.")
    client.postgrest.auth(response.session.access_token)
    try:
        profile = (
            client.table("profiles")
            .select("role")
            .eq("user_id", response.user.id)
            .eq("workspace_id", workspace_id)
            .maybe_single()
            .execute()
            .data
        )
    except Exception as exc:
        raise SystemExit("Could not verify membership in the isolated test workspace.") from exc
    if not profile or profile.get("role") not in {"admin", "reviewer"}:
        raise SystemExit("This account has no reviewer/admin role in the isolated test workspace.")

    lines = ENV_PATH.read_text(encoding="utf-8-sig").splitlines()
    token_line = f"SUPABASE_ACCESS_TOKEN={response.session.access_token}"
    for index, line in enumerate(lines):
        if line.partition("=")[0].strip() == "SUPABASE_ACCESS_TOKEN":
            lines[index] = token_line
            break
    else:
        lines.append(token_line)
    ENV_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(
        f"Signed in and verified {profile['role']} access for the isolated workspace. "
        "A short-lived access token was saved to the ignored local .env; the password was not saved."
    )


if __name__ == "__main__":
    main()
