from pydantic_settings import BaseSettings
from typing import Optional

class Settings(BaseSettings):
    """Application settings schema reading from environment variables or .env file.
    Critical secrets are required fields without defaults, triggering startup validation errors.
    """
    DATABASE_URL: str
    
    JWT_SECRET: str
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    
    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379
    REDIS_DB: int = 0
    
    # 32-byte url-safe base64 key for Fernet symmetric encryption
    ENCRYPTION_KEY: str
    
    # Machine-to-Machine (M2M) API keys for external integration (like Eerly Studio)
    M2M_API_KEY: str

    # Qdrant configuration
    QDRANT_URL: str = "http://localhost:6334"
    QDRANT_API_KEY: Optional[str] = None

    # OpenAI & LiteLLM Configuration
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL_NAME: str = "azure_ai/kimi-k2.6"
    OPENAI_API_BASE: Optional[str] = None

    LITELLM_API_KEY: Optional[str] = None
    LITELLM_BASE_URL: Optional[str] = None
    LITELLM_MODEL_NAME: Optional[str] = "azure_ai/kimi-k2.6"

    class Config:
        env_file = ".env"
        extra = "allow"

# Instantiate and trigger environment validation immediately at import time
settings = Settings()
