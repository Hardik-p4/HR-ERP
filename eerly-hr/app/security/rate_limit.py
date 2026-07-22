import time
from fastapi import Request, HTTPException, Security, status
import redis
from app.config.settings import settings
import logging

logger = logging.getLogger(__name__)

# Redis Connection setup for rate-limiting and cache
try:
    r_client = redis.Redis(
        host=settings.REDIS_HOST,
        port=settings.REDIS_PORT,
        db=settings.REDIS_DB,
        decode_responses=True
    )
    r_client.ping()
    REDIS_AVAILABLE = True
except Exception as e:
    logger.warning(f"Redis is not available. Rate limiting will fall back to in-memory dict: {e}")
    r_client = None
    REDIS_AVAILABLE = False

# Fallback in-memory store for rate limiting when Redis is down
_in_memory_limits = {}

def check_rate_limit(key: str, limit: int, window: int) -> bool:
    """Implements a sliding window rate limiter."""
    now = time.time()
    if REDIS_AVAILABLE and r_client is not None:
        try:
            # sliding window using Redis sorted sets
            pipe = r_client.pipeline()
            # remove old elements outside window
            pipe.zremrangebyscore(key, 0, now - window)
            # add current request timestamp
            pipe.zadd(key, {str(now): now})
            # get all elements within window
            pipe.zcard(key)
            # set expiry on the set to save memory
            pipe.expire(key, window)
            _, _, card, _ = pipe.execute()
            return card <= limit
        except Exception as e:
            logger.error(f"Redis rate limit check failed, falling back to memory: {e}")
    
    # In-memory fallback
    if key not in _in_memory_limits:
        _in_memory_limits[key] = []
    
    # Clean old requests
    _in_memory_limits[key] = [t for t in _in_memory_limits[key] if t > now - window]
    # Add new request
    _in_memory_limits[key].append(now)
    return len(_in_memory_limits[key]) <= limit


class RateLimitDependency:
    def __init__(self, limit: int = 60, window: int = 60):
        self.limit = limit
        self.window = window

    async def __call__(self, request: Request):
        client_ip = request.client.host if request.client else "unknown"
        key = f"rate_limit:{client_ip}"
        if not check_rate_limit(key, self.limit, self.window):
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Rate limit exceeded. Please try again later."
            )


# Brute force protection utilities
def record_login_failure(identifier: str) -> int:
    """Tracks login failures per identifier (e.g. email or IP)."""
    key = f"login_failures:{identifier}"
    if REDIS_AVAILABLE and r_client is not None:
        try:
            failures = r_client.incr(key)
            if failures == 1:
                r_client.expire(key, 900)  # Expiry 15 minutes
            return failures
        except Exception as e:
            logger.error(f"Redis login failure tracking error: {e}")
    return 1  # Default to 1 failure logged if redis is down

def is_blocked(identifier: str) -> bool:
    """Checks if an identifier is blocked due to excessive failures (max 5 failures)."""
    key = f"login_failures:{identifier}"
    if REDIS_AVAILABLE and r_client is not None:
        try:
            val = r_client.get(key)
            if val and int(val) >= 5:
                return True
        except Exception as e:
            logger.error(f"Redis block check failed: {e}")
    return False

def clear_login_failures(identifier: str) -> None:
    """Clears failure counter after successful login."""
    key = f"login_failures:{identifier}"
    if REDIS_AVAILABLE and r_client is not None:
        try:
            r_client.delete(key)
        except Exception as e:
            logger.error(f"Redis clear failures failed: {e}")


# M2M API Key validation dependency
from app.security.authentication.oauth2 import api_key_scheme

async def validate_api_key(api_key: str = Security(api_key_scheme)):
    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="API Key header X-API-Key missing."
        )
    if api_key != settings.M2M_API_KEY:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid API Key."
        )
    return {"client": "M2M_CLIENT", "roles": ["ADMIN"]}
