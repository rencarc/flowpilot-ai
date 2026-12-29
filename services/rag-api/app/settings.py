from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    supabase_url: str
    supabase_anon_key: str
    openai_api_key: str
    openai_model: str = "gpt-4.1-mini"
    openai_embedding_model: str = "text-embedding-3-small"
    rag_min_similarity: float = 0.2
    # Keep enough fused candidates to let deterministic scope checks compare
    # region/audience-specific rules before selecting the final citations.
    rag_top_k: int = 10
    rag_candidate_k: int = 12

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
