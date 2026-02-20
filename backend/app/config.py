"""
Configuration module for environment variables and feature flags
"""

import os
from typing import Literal
from dotenv import load_dotenv

# Load environment variables
load_dotenv()


class Config:
    """Application configuration from environment variables"""

    # Agent mode
    AGENT_MODE: Literal["basic", "llm"] = os.getenv("AGENT_MODE", "llm")

    # AG-UI Protocol - ALWAYS ENABLED (Phase 8: Migration Complete)
    USE_AGUI_PROTOCOL: bool = True  # Permanently enabled after migration

    # OpenAI API Key (for LLM mode)
    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")

    # Redis configuration (optional)
    REDIS_HOST: str = os.getenv("REDIS_HOST", "localhost")
    REDIS_PORT: int = int(os.getenv("REDIS_PORT", "6379"))

    @classmethod
    def is_llm_mode(cls) -> bool:
        """Check if LLM mode is enabled"""
        return cls.AGENT_MODE == "llm"

    @classmethod
    def is_agui_protocol_enabled(cls) -> bool:
        """Check if AG-UI protocol is enabled"""
        return cls.USE_AGUI_PROTOCOL

    @classmethod
    def get_openai_key(cls) -> str:
        """Get OpenAI API key"""
        if not cls.OPENAI_API_KEY:
            raise ValueError("OPENAI_API_KEY not set in environment")
        return cls.OPENAI_API_KEY


# Create a singleton instance
config = Config()
