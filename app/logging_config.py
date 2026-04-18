"""
Structured Logging Configuration
================================
Configures structlog for JSON output with trace correlation.
"""
import logging
import sys

import structlog

from app.middleware import get_trace_id, get_request_id

SERVICE_NAME = "contoso-orders-api"


def add_service_context(logger, method_name, event_dict):
    """Add service name and correlation IDs to all log entries."""
    event_dict["service"] = SERVICE_NAME
    
    trace_id = get_trace_id()
    if trace_id:
        event_dict["trace_id"] = trace_id
    
    request_id = get_request_id()
    if request_id:
        event_dict["request_id"] = request_id
    
    return event_dict


def configure_logging() -> None:
    """Configure structured logging for the service."""
    # Configure structlog
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            add_service_context,
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.UnicodeDecoder(),
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(logging.INFO),
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )
    
    # Configure standard library logging to use structlog
    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=logging.INFO,
    )
