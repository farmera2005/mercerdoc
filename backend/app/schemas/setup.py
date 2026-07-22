from pydantic import BaseModel


class SetupStatus(BaseModel):
    needs_setup: bool
    ai_scan_configured: bool
    semantic_search_configured: bool


class AiConfigOut(BaseModel):
    anthropic_configured: bool
    voyage_configured: bool


class AiConfigUpdate(BaseModel):
    anthropic_api_key: str | None = None
    voyage_api_key: str | None = None
    clear_anthropic_key: bool = False
    clear_voyage_key: bool = False
