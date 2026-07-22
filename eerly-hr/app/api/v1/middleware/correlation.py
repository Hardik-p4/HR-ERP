import uuid
from starlette.middleware.base import BaseHTTPMiddleware
from fastapi import Request, Response

class CorrelationMiddleware(BaseHTTPMiddleware):
    """Middleware to inject and propagate X-Request-ID and X-Correlation-ID 
    across all inbound request headers and outbound response headers.
    """
    async def dispatch(self, request: Request, call_next) -> Response:
        # Extract existing IDs or generate fresh trace UUIDs
        request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        correlation_id = request.headers.get("X-Correlation-ID") or str(uuid.uuid4())
        
        # Store in request state for downstream endpoint or logging access
        request.state.request_id = request_id
        request.state.correlation_id = correlation_id
        
        # Proceed with request pipeline execution
        response: Response = await call_next(request)
        
        # Propagate tracing headers back to client response
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Correlation-ID"] = correlation_id
        
        return response
