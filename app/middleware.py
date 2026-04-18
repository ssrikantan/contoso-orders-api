"""
Request Context Middleware
==========================
Middleware for W3C trace propagation and request correlation.
"""
from contextvars import ContextVar
from typing import Optional, Tuple
import uuid

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

# Context variables for trace propagation
trace_id_var: ContextVar[str] = ContextVar("trace_id", default="")
request_id_var: ContextVar[str] = ContextVar("request_id", default="")
span_id_var: ContextVar[str] = ContextVar("span_id", default="")


def get_trace_id() -> str:
    """Get the current trace ID from context."""
    return trace_id_var.get()


def get_request_id() -> str:
    """Get the current request ID from context."""
    return request_id_var.get()


def get_span_id() -> str:
    """Get the current span ID from context."""
    return span_id_var.get()


def generate_trace_id() -> str:
    """Generate a new trace ID (32 hex characters)."""
    return uuid.uuid4().hex


def generate_span_id() -> str:
    """Generate a new span ID (16 hex characters)."""
    return uuid.uuid4().hex[:16]


def parse_traceparent(traceparent: str) -> Optional[Tuple[str, str]]:
    """
    Parse W3C traceparent header.
    Format: 00-<trace_id>-<parent_span_id>-<flags>
    
    Returns tuple of (trace_id, parent_span_id) or None if invalid.
    """
    if not traceparent:
        return None
    
    parts = traceparent.split("-")
    if len(parts) != 4:
        return None
    
    version, trace_id, parent_span_id, flags = parts
    
    # Validate version (should be "00" for current spec)
    if version != "00":
        return None
    
    # Validate trace_id (32 hex characters)
    if len(trace_id) != 32:
        return None
    
    try:
        int(trace_id, 16)
    except ValueError:
        return None
    
    # Validate parent_span_id (16 hex characters)
    if len(parent_span_id) != 16:
        return None
    
    try:
        int(parent_span_id, 16)
    except ValueError:
        return None
    
    return trace_id, parent_span_id


class RequestContextMiddleware(BaseHTTPMiddleware):
    """
    Middleware for handling trace propagation and request context.
    
    Extracts trace_id from W3C traceparent header and request_id from
    x-request-id header. Generates new IDs if not present.
    """
    
    async def dispatch(self, request: Request, call_next) -> Response:
        # Extract or generate trace_id from traceparent header
        traceparent = request.headers.get("traceparent", "")
        parsed = parse_traceparent(traceparent)
        
        if parsed:
            trace_id, parent_span_id = parsed
        else:
            trace_id = generate_trace_id()
            parent_span_id = None
        
        # Generate new span for this service
        span_id = generate_span_id()
        
        # Extract or generate request_id
        request_id = request.headers.get("x-request-id", "") or str(uuid.uuid4())
        
        # Set context variables for logging
        trace_id_var.set(trace_id)
        span_id_var.set(span_id)
        request_id_var.set(request_id)
        
        # Process request
        response: Response = await call_next(request)
        
        # Set response headers
        response.headers["x-trace-id"] = trace_id
        response.headers["x-request-id"] = request_id
        
        return response
