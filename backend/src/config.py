"""Central configuration. Every tunable lives here and can be set through environment variables."""
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(".env", "../.env"), extra="ignore")

    # --- storage -----------------------------------------------------------
    database_url: str = "sqlite:///./twiggy.db"
    data_dir: str = str(REPO_ROOT / "data")
    seed_on_startup: bool = True

    # --- auth --------------------------------------------------------------
    token_ttl_hours: int = 24 * 14
    eval_token_enabled: bool = True
    eval_user_ttl_hours: int = 48
    rate_limit_per_minute: int = 240

    # --- commerce rules (enforced in code, see service/guardrails.py) ------
    confirmation_ttl_seconds: int = 600
    high_value_threshold: int = 2000
    delivery_fee: int = 0
    max_qty_per_item: int = 20
    max_cart_qty: int = 50
    travel_min_per_km: float = 3.0
    handoff_minutes: float = 5.0

    # --- order simulator (cumulative seconds since PLACED) -----------------
    sim_enabled: bool = True
    sim_accept_s: int = 5
    sim_prepare_s: int = 15
    sim_out_s: int = 45
    sim_deliver_s: int = 90

    # --- web ---------------------------------------------------------------
    cors_origins: str = "*"
    serve_frontend: bool = True
    port: int = 8000
    mcp_internal_url: str = ""  # leave empty to talk to /mcp in-process

    # --- LLM (any OpenAI-compatible endpoint) ------------------------------
    llm_provider: str = "groq"  # groq | openrouter | gemini | openai | mock
    llm_api_key: str = ""
    llm_model: str = ""
    llm_base_url: str = ""
    llm_input_price_per_m: float = 0.0  # USD per 1M tokens, used for eval cost
    llm_output_price_per_m: float = 0.0
    agent_max_steps: int = 10

    @property
    def sqlalchemy_url(self) -> str:
        url = self.database_url
        if url.startswith("postgres://"):
            url = "postgresql+psycopg2://" + url[len("postgres://"):]
        elif url.startswith("postgresql://"):
            url = "postgresql+psycopg2://" + url[len("postgresql://"):]
        return url


@lru_cache
def get_settings() -> Settings:
    return Settings()
