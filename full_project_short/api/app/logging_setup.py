"""Logging setup: the model's routing / RAG decisions are written to a log file
INSIDE the container (LOG_FILE), and also echoed to stdout (docker logs).

Use get_logger("agent.decisions") in the agent nodes and log each decision the
model makes (route choice, search query, retrieval scores, etc.). Read them with:
    docker compose exec api cat /app/logs/agent.log
"""

import logging
import os
from logging.handlers import RotatingFileHandler

from app.config import LOG_FILE

_configured = False


def setup_logging() -> None:
    global _configured
    if _configured:
        return

    os.makedirs(os.path.dirname(LOG_FILE), exist_ok=True)
    fmt = logging.Formatter("%(asctime)s | %(levelname)-5s | %(name)s | %(message)s")

    # Parent "agent" logger owns the handlers; children (agent.decisions) propagate up.
    logger = logging.getLogger("agent")
    logger.setLevel(logging.INFO)
    logger.propagate = False

    file_handler = RotatingFileHandler(LOG_FILE, maxBytes=2_000_000, backupCount=3)
    file_handler.setFormatter(fmt)
    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(fmt)

    logger.handlers.clear()
    logger.addHandler(file_handler)
    logger.addHandler(stream_handler)
    _configured = True


def get_logger(name: str = "agent") -> logging.Logger:
    setup_logging()
    return logging.getLogger(name)
