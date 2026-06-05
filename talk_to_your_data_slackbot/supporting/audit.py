"""Audit log — one record per job."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, timezone

logger = logging.getLogger(__name__)


@dataclass
class AuditRecord:
    job_id: str
    user_id: str
    channel_id: str
    dataset_id: str | None
    status: str
    latency_ms: int
    created_at: datetime


def log_job(record: AuditRecord) -> None:
    """MVP: structured log line. Replace with DB insert in production."""
    logger.info(
        "audit job_id=%s user=%s dataset=%s status=%s latency_ms=%s",
        record.job_id,
        record.user_id,
        record.dataset_id,
        record.status,
        record.latency_ms,
    )


def utcnow() -> datetime:
    return datetime.now(timezone.utc)
