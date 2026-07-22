from fastapi import FastAPI, Request
from fastapi.responses import PlainTextResponse
import time
from typing import Dict

# Global counters for Prometheus metrics
_request_counter = 0
_latency_accumulator = 0.0
_status_codes_counter: Dict[int, int] = {}
_embedding_fallback_counter = 0

def increment_embedding_fallback_counter() -> None:
    global _embedding_fallback_counter
    _embedding_fallback_counter += 1

def setup_telemetry(app: FastAPI) -> None:
    """Configures http metrics middleware and exposes Prometheus /metrics endpoint."""
    
    @app.middleware("http")
    async def metrics_middleware(request: Request, call_next):
        global _request_counter, _latency_accumulator
        
        start_time = time.time()
        response = await call_next(request)
        latency = time.time() - start_time
        
        # Exclude metrics route itself from analytics tracking
        if request.url.path != "/metrics":
            _request_counter += 1
            _latency_accumulator += latency
            status = response.status_code
            _status_codes_counter[status] = _status_codes_counter.get(status, 0) + 1
            
        return response

    @app.get("/metrics", tags=["System"], response_class=PlainTextResponse)
    async def metrics():
        """Exposes standard HTTP metrics in Prometheus scraper text format."""
        metrics_output = [
            "# HELP http_requests_total Total number of HTTP requests processed by Eerly HR.",
            "# TYPE http_requests_total counter",
            f"http_requests_total {_request_counter}",
            "# HELP http_request_duration_seconds_sum Cumulative sum of request latencies.",
            "# TYPE http_request_duration_seconds_sum counter",
            f"http_request_duration_seconds_sum {_latency_accumulator:.6f}",
            "# HELP ai_embedding_fallback_total Total number of times dummy SHA-256 embedding fallback was executed.",
            "# TYPE ai_embedding_fallback_total counter",
            f"ai_embedding_fallback_total {_embedding_fallback_counter}"
        ]
        
        for status_code, count in _status_codes_counter.items():
            metrics_output.append(
                f'http_requests_by_status_total{{status="{status_code}"}} {count}'
            )
            
        return "\n".join(metrics_output) + "\n"
