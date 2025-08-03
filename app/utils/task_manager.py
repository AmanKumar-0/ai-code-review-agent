"""Task management utilities for handling analysis tasks."""

from typing import Optional, Dict, Any, List, Union
from datetime import datetime
from contextlib import contextmanager
import structlog

from app.core.database import get_sync_db
from app.models.database import AnalysisTask, TaskStatus
from app.utils.error_handlers import (
    handle_database_errors,
    safe_database_operation,
    DatabaseError,
    ValidationError
)

logger = structlog.get_logger(__name__)


class TaskManager:
    """
    Utility class for managing analysis tasks with enhanced error handling and type safety.
    
    This class provides a context manager interface for safely updating task status,
    progress, and metadata with proper database transaction handling.
    
    Example:
        with TaskManager(task_id) as tm:
            tm.update_progress(50, TaskStatus.PROCESSING)
            tm.update_status("Analyzing security vulnerabilities...")
    """
    
    def __init__(self, task_id: str) -> None:
        """
        Initialize task manager for a specific task.
        
        Args:
            task_id: Unique identifier for the analysis task
            
        Raises:
            ValidationError: If task_id is invalid
        """
        if not task_id or not isinstance(task_id, str) or len(task_id.strip()) == 0:
            raise ValidationError(
                "Invalid task ID provided",
                details={"task_id": task_id, "type": type(task_id).__name__}
            )
            
        self.task_id = task_id.strip()
        self._db: Optional[Any] = None
        self._task_cache: Optional[AnalysisTask] = None
    
    def __enter__(self) -> 'TaskManager':
        """
        Context manager entry with database connection setup.
        
        Returns:
            Self instance for method chaining
            
        Raises:
            DatabaseError: If database connection fails
        """
        try:
            self._db = get_sync_db()
            return self
        except Exception as e:
            logger.error("Failed to initialize database connection", error=str(e))
            raise DatabaseError(
                "Could not establish database connection for task management",
                details={"task_id": self.task_id},
                original_error=e
            ) from e
    
    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        """
        Context manager exit with cleanup and error handling.
        
        Args:
            exc_type: Exception type if an exception occurred
            exc_val: Exception value if an exception occurred  
            exc_tb: Exception traceback if an exception occurred
        """
        if self._db:
            try:
                if exc_type is None:
                    # No exception occurred, commit any pending changes
                    self._db.commit()
                else:
                    # Exception occurred, rollback changes
                    self._db.rollback()
                    logger.warning(
                        "Rolling back task manager changes due to exception",
                        task_id=self.task_id,
                        exc_type=exc_type.__name__ if exc_type else None
                    )
            except Exception as e:
                logger.error("Error during task manager cleanup", error=str(e))
            finally:
                self._db.close()
    
    @handle_database_errors("task progress update")
    def update_progress(
        self, 
        progress: int, 
        status: Optional[TaskStatus] = None, 
        error_message: Optional[str] = None,
        metadata_update: Optional[Dict[str, Any]] = None
    ) -> bool:
        """
        Update task progress and status with validation.
        
        Args:
            progress: Progress percentage (0-100)
            status: Optional new task status
            error_message: Optional error message if task failed
            metadata_update: Optional metadata updates to merge
            
        Returns:
            True if update successful, False otherwise
            
        Raises:
            ValidationError: If progress value is invalid
            DatabaseError: If database update fails
        """
        # Validate progress value
        if not isinstance(progress, int) or progress < 0 or progress > 100:
            raise ValidationError(
                f"Invalid progress value: {progress}",
                details={"progress": progress, "valid_range": "0-100"}
            )
            
        task = self._get_task()
        if not task:
            return False
        
        # Update basic fields
        task.progress = progress
        task.updated_at = datetime.utcnow()
        
        # Update status if provided
        if status:
            if not isinstance(status, TaskStatus):
                raise ValidationError(
                    f"Invalid status type: {type(status)}",
                    details={"status": str(status), "expected_type": "TaskStatus"}
                )
            task.status = status
            
            # Set timestamps based on status
            if status == TaskStatus.PROCESSING and not task.started_at:
                task.started_at = datetime.utcnow()
            elif status in [TaskStatus.COMPLETED, TaskStatus.FAILED, TaskStatus.CANCELLED]:
                task.completed_at = datetime.utcnow()
        
        # Update error message if provided
        if error_message:
            task.error_message = error_message
            
        # Update metadata if provided
        if metadata_update:
            current_metadata = task.task_metadata or {}
            current_metadata.update(metadata_update)
            task.task_metadata = current_metadata
        
        try:
            self._db.commit()
            logger.info(
                "Task progress updated successfully",
                task_id=self.task_id,
                progress=progress,
                status=status.value if status else None
            )
            return True
        except Exception as e:
            self._db.rollback()
            logger.error(
                "Failed to update task progress",
                task_id=self.task_id,
                error=str(e)
            )
            raise DatabaseError(
                "Failed to update task progress in database",
                details={"task_id": self.task_id, "progress": progress},
                original_error=e
            ) from e
    
    def _get_task(self) -> Optional[AnalysisTask]:
        """
        Get task from database with caching.
        
        Returns:
            AnalysisTask instance or None if not found
        """
        if self._task_cache is None:
            self._task_cache = self._db.query(AnalysisTask).filter(
                AnalysisTask.id == self.task_id
            ).first()
            
            if not self._task_cache:
                logger.error("Task not found in database", task_id=self.task_id)
                
        return self._task_cache

    @handle_database_errors("task status marking")
    def mark_failed(self, error_message: str) -> bool:
        """
        Mark task as failed with error message.
        
        Args:
            error_message: Description of the failure
            
        Returns:
            True if successfully marked as failed
        """
        return self.update_progress(
            progress=0, 
            status=TaskStatus.FAILED, 
            error_message=error_message
        )
    
    @handle_database_errors("task completion marking")
    def mark_completed(self) -> bool:
        """
        Mark task as completed successfully.
        
        Returns:
            True if successfully marked as completed
        """
        return self.update_progress(
            progress=100, 
            status=TaskStatus.COMPLETED
        )
    
    @handle_database_errors("status message update")
    def update_status(self, status_message: str) -> bool:
        """
        Update task with a status message for progress tracking.
        
        Args:
            status_message: Human-readable status message
            
        Returns:
            True if successfully updated, False otherwise
        """
        if not status_message or not isinstance(status_message, str):
            raise ValidationError(
                "Invalid status message",
                details={"status_message": status_message}
            )
            
        task = self._get_task()
        if not task:
            return False
            
        # Update metadata with status message
        current_metadata = task.task_metadata or {}
        
        # Keep history of status messages
        if 'status_history' not in current_metadata:
            current_metadata['status_history'] = []
            
        current_metadata['status_history'].append({
            'message': status_message,
            'timestamp': datetime.utcnow().isoformat()
        })
        
        # Keep only last 10 status messages to avoid bloat
        if len(current_metadata['status_history']) > 10:
            current_metadata['status_history'] = current_metadata['status_history'][-10:]
            
        current_metadata['current_status'] = status_message
        
        return self.update_progress(
            progress=task.progress,  # Keep current progress
            metadata_update=current_metadata
        )


@contextmanager
def manage_task(task_id: str):
    """
    Context manager factory for task management.
    
    Args:
        task_id: Unique identifier for the analysis task
        
    Yields:
        TaskManager: Configured task manager instance
        
    Example:
        with manage_task(task_id) as tm:
            tm.update_progress(50)
            tm.update_status("Processing files...")
    """
    with TaskManager(task_id) as tm:
        yield tm



