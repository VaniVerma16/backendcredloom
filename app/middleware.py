"""
Middleware for rate limiting and logging.
"""
import time
import uuid
from fastapi import Request, HTTPException, status
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response
from collections import defaultdict
from datetime import datetime, timedelta, timezone

# Simple in-memory rate limiter (use Redis in production)
_rate_limit_store: dict[str, list[float]] = defaultdict(list)


class RequestIDMiddleware(BaseHTTPMiddleware):
    """Middleware to add request ID to each request."""
    
    async def dispatch(self, request: Request, call_next):
        request.state.request_id = str(uuid.uuid4())
        response = await call_next(request)
        response.headers["X-Request-ID"] = request.state.request_id
        return response


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Rate limiting middleware."""
    
    def __init__(self, app, requests_per_minute: int = 60):
        super().__init__(app)
        self.requests_per_minute = requests_per_minute
    
    async def dispatch(self, request: Request, call_next):
        # Skip rate limiting for health checks
        if request.url.path == "/healthz":
            return await call_next(request)
        
        # Get client identifier (IP address or wallet from token)
        client_id = request.client.host if request.client else "unknown"
        
        # Check rate limit
        now = time.time()
        window_start = now - 60  # 1 minute window
        
        # Clean old entries
        _rate_limit_store[client_id] = [
            ts for ts in _rate_limit_store[client_id]
            if ts > window_start
        ]
        
        # Check limit
        if len(_rate_limit_store[client_id]) >= self.requests_per_minute:
            return Response(
                content='{"detail": "Rate limit exceeded"}',
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                media_type="application/json"
            )
        
        # Record request
        _rate_limit_store[client_id].append(now)
        
        # Process request
        response = await call_next(request)
        return response


class LoggingMiddleware(BaseHTTPMiddleware):
    """Request logging middleware."""
    
    async def dispatch(self, request: Request, call_next):
        start_time = time.time()
        
        # Log request (use timezone-aware UTC datetimes)
        print(f"[{datetime.now(timezone.utc).isoformat()}] {request.method} {request.url.path}")
        
        # Process request
        response = await call_next(request)
        
        # Log response (use timezone-aware UTC datetimes)
        process_time = time.time() - start_time
        print(f"[{datetime.now(timezone.utc).isoformat()}] {request.method} {request.url.path} - {response.status_code} - {process_time:.3f}s")
        
        return response
