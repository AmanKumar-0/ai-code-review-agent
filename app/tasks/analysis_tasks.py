"""Celery tasks for code analysis with clean separation of concerns."""

import structlog
from typing import Optional
from datetime import datetime, timedelta

from celery import current_task
from sqlalchemy.orm import Session

from app.core.celery_app import celery_app
from app.core.database import get_sync_db
from app.models.database import AnalysisTask

logger = structlog.get_logger(__name__)


@celery_app.task(bind=True, name="app.tasks.analysis_tasks.analyze_pr_task")
def analyze_pr_task(self, task_id: str, repo_url: str, pr_number: int, github_token: Optional[str] = None):
    """
    Analyze a GitHub pull request using the adaptive agent.
    
    Clean, focused implementation using utility classes for separation of concerns.
    """
    from app.utils.analysis_executor import AnalysisExecutor, run_async_analysis
    from app.utils.results_persister import ResultsPersister, calculate_analysis_summary
    from app.utils.task_manager import TaskManager
    
    db = None
    
    try:
        logger.info(f"Starting PR analysis task {task_id}")
        
        # Initialize database connection
        db = get_sync_db()
        
        # Create analysis executor
        executor = AnalysisExecutor(task_id, repo_url, pr_number, github_token)
        
        # Execute analysis workflow
        agent_response = run_async_analysis(executor, db)
        
        # Save results to database
        persister = ResultsPersister(db)
        if not persister.save_agent_response(task_id, agent_response):
            raise Exception("Failed to save analysis results")
        
        # Mark task as completed
        with TaskManager(task_id) as task_manager:
            task_manager.mark_completed()
        
        # Calculate and return summary
        summary = calculate_analysis_summary(agent_response)
        
        logger.info(
            f"Completed PR analysis task {task_id}",
            **summary
        )
        
        return {
            "task_id": task_id,
            "status": "completed",
            **summary,
            "metadata": agent_response.metadata
        }
        
    except Exception as e:
        logger.error(f"PR analysis task failed: {e}")
        
        # Mark task as failed
        try:
            with TaskManager(task_id) as task_manager:
                task_manager.mark_failed(str(e))
        except Exception as tm_error:
            logger.error(f"Failed to update task status: {tm_error}")
        
        # Re-raise the original exception
        raise Exception(f"Analysis task failed: {e}")
        
    finally:
        if db:
            db.close()

@celery_app.task(name="app.tasks.analysis_tasks.cleanup_old_tasks")
def cleanup_old_tasks():
    """Clean up old analysis tasks and their results."""
    try:
        db = get_sync_db()
        
        # Delete tasks older than 30 days
        cutoff_date = datetime.utcnow() - timedelta(days=30)
        
        old_tasks = db.query(AnalysisTask).filter(
            AnalysisTask.created_at < cutoff_date
        ).all()
        
        for task in old_tasks:
            db.delete(task)  # Cascade will handle results and issues
        
        db.commit()
        db.close()
        
        logger.info(f"Cleaned up {len(old_tasks)} old tasks")
        
    except Exception as e:
        logger.error(f"Failed to cleanup old tasks: {e}")


@celery_app.task(name="app.tasks.analysis_tasks.health_check")
def health_check():
    """Health check task for monitoring Celery workers."""
    return {
        "status": "healthy",
        "timestamp": current_task.request.delivered or "unknown",
        "worker_id": current_task.request.hostname or "unknown"
    }
