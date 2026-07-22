import time
from contextlib import contextmanager
from typing import Generator
import logging
from app.security.rate_limit import REDIS_AVAILABLE, r_client

logger = logging.getLogger(__name__)

# Fallback in-memory dictionary tracking lock expirations
_in_memory_locks = {}

@contextmanager
def acquire_lock(lock_name: str, expire_seconds: int = 600) -> Generator[bool, None, None]:
    """Context manager to acquire a Redis-based distributed lock to prevent double-firing.
    Yields True if acquired successfully, False if already locked.
    """
    key = f"lock:{lock_name}"
    acquired = False
    
    if REDIS_AVAILABLE and r_client is not None:
        try:
            # Set key only if it does not exist (NX) with an expiration time (EX)
            acquired = bool(r_client.set(key, "locked", nx=True, ex=expire_seconds))
        except Exception as e:
            logger.error(f"Redis distributed lock acquisition error for '{lock_name}': {e}")
            acquired = False
            
    # Fallback to local memory tracking if Redis is offline
    if not REDIS_AVAILABLE or r_client is None:
        now = time.time()
        # Clean expired in-memory locks
        for k, expiry in list(_in_memory_locks.items()):
            if now > expiry:
                _in_memory_locks.pop(k, None)
                
        if key not in _in_memory_locks:
            _in_memory_locks[key] = now + expire_seconds
            acquired = True
        else:
            acquired = False
            
    try:
        yield acquired
    finally:
        if acquired:
            # Release lock on successful block exit
            if REDIS_AVAILABLE and r_client is not None:
                try:
                    r_client.delete(key)
                except Exception as e:
                    logger.error(f"Redis distributed lock release error for '{lock_name}': {e}")
            else:
                _in_memory_locks.pop(key, None)
