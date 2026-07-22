from fastapi.security import OAuth2PasswordBearer, APIKeyHeader

# User Authentication scheme via standard OAuth2 password flow
oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl="api/v1/auth/login",
    auto_error=False
)

# Machine-to-Machine (M2M) Authentication scheme for external adapters
api_key_scheme = APIKeyHeader(
    name="X-API-Key",
    auto_error=False
)
