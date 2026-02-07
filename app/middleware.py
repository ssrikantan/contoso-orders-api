"""
RequestContextMiddleware for W3C traceparent propagation and request correlation.
"""
import uuid
from contextvars import ContextVar

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

_trace_id_ctx: ContextVar[str] = ContextVar("trace_id", default="")
_request_id_ctx: ContextVar[str] = ContextVar("request_id", default="")


def get_trace_id() -> str:
    """Return the current trace_id from context."""
    return _trace_id_ctx.get()


def get_request_id() -> str:
    """Return the current request_id from context."""
    return _request_id_ctx.get()


def _parse_traceparent(header: str) -> str | None:
    """Extract trace_id from a W3C traceparent header (00-<trace_id>-<span_id>-<flags>)."""
    parts = header.split("-")
    if len(parts) == 4 and len(parts[1]) == 32:
        return parts[1]
    return None


class RequestContextMiddleware(BaseHTTPMiddleware):
    """Middleware that extracts/generates trace and request IDs for every request."""

    async def dispatch(self, request: Request, call_next) -> Response:
        # Extract or generate trace_id
        traceparent = request.headers.get("traceparent", "")
        trace_id = _parse_traceparent(traceparent) if traceparent else None
        if not trace_id:
            trace_id = uuid.uuid4().hex

        # Extract or generate request_id
        request_id = request.headers.get("x-request-id", "") or uuid.uuid4().hex

        _trace_id_ctx.set(trace_id)
        _request_id_ctx.set(request_id)

        response: Response = await call_next(request)

        response.headers["x-trace-id"] = trace_id
        response.headers["x-request-id"] = request_id

        return response
