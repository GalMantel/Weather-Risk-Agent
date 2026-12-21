"""JSON logging via structlog (also formats stdlib logging). Never logs secrets."""
from __future__ import annotations

import logging
import re

import structlog

_SECRET_KEY = re.compile(r"(api[_-]?key|secret|authorization|token|password)", re.I)
_SECRET_VAL = re.compile(r"(sk-[A-Za-z0-9_\-]{8,}|sk-ant-[A-Za-z0-9_\-]{8,})")


def redact_secrets(_, __, event_dict: dict) -> dict:
    for k, v in list(event_dict.items()):
        if _SECRET_KEY.search(k):
            event_dict[k] = "***"
        elif isinstance(v, str):
            event_dict[k] = _SECRET_VAL.sub("***", v)
    return event_dict


def configure_logging(level: str = "INFO") -> None:
    shared = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_log_level,
        structlog.processors.TimeStamper(fmt="iso", utc=True, key="timestamp"),
        redact_secrets,
    ]
    structlog.configure(
        processors=[*shared, structlog.stdlib.ProcessorFormatter.wrap_for_formatter],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=False,
    )
    handler = logging.StreamHandler()
    handler.setFormatter(structlog.stdlib.ProcessorFormatter(
        foreign_pre_chain=shared,
        processors=[structlog.stdlib.ProcessorFormatter.remove_processors_meta,
                    structlog.processors.JSONRenderer()],
    ))
    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(level.upper())
    logging.getLogger("httpx").setLevel(logging.WARNING)  # URLs may carry keys/coords


def get_logger(name: str = "app"):
    return structlog.get_logger(name)
