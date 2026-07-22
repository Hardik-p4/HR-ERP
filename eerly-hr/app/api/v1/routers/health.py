from fastapi import APIRouter, Depends, status, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import text
from app.database.session.session import get_db
from app.security.rate_limit import REDIS_AVAILABLE, r_client
import logging

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/health", tags=["Health"])

@router.get("/liveness", status_code=status.HTTP_200_OK)
async def liveness():
    """Simple check to verify the API service process is active."""
    return {"status": "alive"}


@router.get("/readiness", status_code=status.HTTP_200_OK)
async def readiness(db: Session = Depends(get_db)):
    """Verifies that the application dependencies (database and Redis cache) 
    are reachable and healthy.
    """
    db_ok = False
    redis_ok = False
    
    # Check Database connection
    try:
        db.execute(text("SELECT 1"))
        db_ok = True
    except Exception as e:
        logger.error(f"Readiness check failed - Database down: {e}")
        
    # Check Redis connection
    if REDIS_AVAILABLE and r_client is not None:
        try:
            r_client.ping()
            redis_ok = True
        except Exception as e:
            logger.error(f"Readiness check failed - Redis down: {e}")
    else:
        # If redis isn't configured, fall back to okay for non-production environments
        redis_ok = True

    if not db_ok or not redis_ok:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "status": "unavailable",
                "database_connected": db_ok,
                "redis_connected": redis_ok
            }
        )

    return {
        "status": "ready",
        "database_connected": db_ok,
        "redis_connected": redis_ok
    }
