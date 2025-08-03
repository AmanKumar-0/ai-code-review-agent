"""Celery application configuration."""

from celery import Celery
from celery.signals import worker_ready, worker_shutdown
import structlog

from app.core.config import settings

logger = structlog.get_logger(__name__)

# Create Celery app
celery_app = Celery(
    "code_review_agent",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
)

# Celery configuration
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    # Remove timeout limits for long-running analysis tasks
    # task_time_limit=settings.TASK_TIMEOUT,
    # task_soft_time_limit=settings.TASK_TIMEOUT - 60,
    worker_max_tasks_per_child=1000,
    worker_disable_rate_limits=True,
    result_expires=3600,  # 1 hour
    task_routes={
        "app.tasks.analysis_tasks.*": {"queue": "code_analysis"},
        "app.tasks.github_tasks.*": {"queue": "github"},
    },
    task_default_queue="default",
    task_default_exchange="default",
    task_default_routing_key="default",
)

# Auto-discover tasks
celery_app.autodiscover_tasks([
    "app.tasks.analysis_tasks",
    "app.tasks.github_tasks",
])

@worker_ready.connect
def worker_ready_handler(sender=None, **kwargs):
    """Handle worker ready signal."""
    logger.info("Celery worker is ready", worker=sender)

@worker_shutdown.connect
def worker_shutdown_handler(sender=None, **kwargs):
    """Handle worker shutdown signal."""
    logger.info("Celery worker is shutting down", worker=sender)
