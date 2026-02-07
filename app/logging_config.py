"""
Structured logging configuration using structlog.
Injects trace_id, request_id, and service name into every log entry.
"""
import logging
import sys

import structlog

SERVICE_NAME = "contoso-orders-api"


def _inject_context(logger, method_name, event_dict):
    """Inject trace_id, request_id, and service into log entries."""
    from app.middleware import get_trace_id, get_request_id

    event_dict.setdefault("service", SERVICE_NAME)
    trace_id = get_trace_id()
    request_id = get_request_id()
    if trace_id:
        event_dict.setdefault("trace_id", trace_id)
    if request_id:
        event_dict.setdefault("request_id", request_id)
    return event_dict


def configure_logging() -> None:
    """Configure structlog for JSON structured logging."""
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.stdlib.add_log_level,
            structlog.stdlib.add_logger_name,
            structlog.processors.TimeStamper(fmt="iso"),
            _inject_context,
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.stdlib.BoundLogger,
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )

    # Route stdlib logging through structlog
    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=logging.INFO,
    )
