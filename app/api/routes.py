"""API routes for the code review agent."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List, Optional
import structlog

from app.core.database import get_db
from app.models.database import AnalysisTask
from app.models.schemas import (
    AnalyzePRRequest,
    AnalysisResponse,
    TaskStatusResponse,
    TaskCreateResponse,
    HealthCheckResponse
)
from app.services.code_review_service import CodeReviewService
from app.core.config import settings
from app.utils.error_handlers import (
    handle_processing_errors,
    create_detailed_error_response,
    ValidationError,
    ProcessingError
)
from datetime import datetime

logger = structlog.get_logger(__name__)
router = APIRouter()


@router.post("/analyze-pr", response_model=TaskCreateResponse)
@handle_processing_errors("PR analysis request", reraise=True)
async def analyze_pull_request(
    request: AnalyzePRRequest,
    db: AsyncSession = Depends(get_db)
) -> TaskCreateResponse:
    """
    Start asynchronous analysis of a GitHub pull request.
    
    This endpoint creates a new analysis task and returns immediately with a task ID.
    The actual analysis is performed asynchronously using Celery.
    
    Args:
        request: Pull request analysis request containing repo URL and PR number
        db: Database session dependency
        
    Returns:
        TaskCreateResponse: Contains task ID and initial status
        
    Raises:
        HTTPException: If request validation fails or task creation fails
        ValidationError: If request data is invalid
        ProcessingError: If task creation process fails
    """
    try:
        # Validate request
        if not request.repo_url or request.pr_number <= 0:
            raise ValidationError(
                "Invalid request parameters",
                details={"repo_url": str(request.repo_url), "pr_number": request.pr_number}
            )
            
        service = CodeReviewService(db)
        return await service.create_analysis_task(request)
        
    except ValidationError:
        raise
    except Exception as e:
        logger.error("Failed to create analysis task", error=str(e), request=request.dict())
        error_response = create_detailed_error_response(e, "analyze_pull_request", {"request": request.dict()})
        raise HTTPException(status_code=500, detail=error_response["error"])


async def _create_analysis_task(request: AnalyzePRRequest, db: AsyncSession) -> AnalysisTask:
    """Create and persist a new analysis task."""
    task = AnalysisTask(
        repo_url=str(request.repo_url),
        pr_number=request.pr_number,
        task_metadata={
            "has_github_token": request.github_token is not None,
            "requested_at": datetime.utcnow().isoformat()
        }
    )
    
    db.add(task)
    await db.commit()
    await db.refresh(task)
    
    return task


@router.get("/status/{task_id}", response_model=TaskStatusResponse)
@handle_processing_errors("task status retrieval", reraise=True)
async def get_task_status(
    task_id: str,
    db: AsyncSession = Depends(get_db)
) -> TaskStatusResponse:
    """
    Get the status of an analysis task.
    
    Returns the current status, progress, and any error messages for the specified task.
    
    Args:
        task_id: Unique identifier for the analysis task
        db: Database session dependency
        
    Returns:
        TaskStatusResponse: Current task status with progress and timestamps
        
    Raises:
        HTTPException: If task is not found (404) or retrieval fails (500)
        ValidationError: If task_id format is invalid
    """
    try:
        # Validate task_id format
        if not task_id or len(task_id.strip()) == 0:
            raise ValidationError(
                "Invalid task ID",
                details={"task_id": task_id, "reason": "empty_or_whitespace"}
            )
        
        # Query task from database
        result = await db.execute(
            select(AnalysisTask).where(AnalysisTask.id == task_id.strip())
        )
        task = result.scalar_one_or_none()
        
        if not task:
            logger.warning("Task not found", task_id=task_id)
            raise HTTPException(status_code=404, detail=f"Task not found: {task_id}")
        
        return TaskStatusResponse(
            task_id=task.id,
            status=task.status,
            progress=task.progress,
            created_at=task.created_at,
            updated_at=task.updated_at,
            started_at=task.started_at,
            completed_at=task.completed_at,
            error_message=task.error_message,
            metadata=task.task_metadata
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to get task status", task_id=task_id, error=str(e))
        raise HTTPException(status_code=500, detail="Failed to get task status")


@router.get("/results/{task_id}", response_model=AnalysisResponse)
async def get_analysis_results(
    task_id: str,
    db: AsyncSession = Depends(get_db)
):
    """
    Get the complete analysis results for a task.
    
    Returns detailed analysis results including all issues found in each file.
    Only available for completed tasks.
    """
    try:
        service = CodeReviewService(db)
        return await service.get_analysis_results(task_id)
        
    except ValueError as e:
        # Handle business logic errors (task not found, not completed)
        if "not found" in str(e):
            raise HTTPException(status_code=404, detail=str(e))
        else:
            raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error("Failed to get analysis results", task_id=task_id, error=str(e))
        raise HTTPException(status_code=500, detail="Failed to get analysis results")


@router.get("/tasks", response_model=List[TaskStatusResponse])
async def list_tasks(
    limit: int = 50,
    offset: int = 0,
    db: AsyncSession = Depends(get_db)
):
    """
    List recent analysis tasks.
    
    Returns a paginated list of analysis tasks ordered by creation time.
    """
    try:
        result = await db.execute(
            select(AnalysisTask)
            .order_by(AnalysisTask.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        tasks = result.scalars().all()
        
        return [
            TaskStatusResponse(
                task_id=task.id,
                status=task.status,
                progress=task.progress,
                created_at=task.created_at,
                updated_at=task.updated_at,
                started_at=task.started_at,
                completed_at=task.completed_at,
                error_message=task.error_message,
                metadata=task.task_metadata
            )
            for task in tasks
        ]
        
    except Exception as e:
        logger.error("Failed to list tasks", error=str(e))
        raise HTTPException(status_code=500, detail="Failed to list tasks")


@router.delete("/tasks/{task_id}")
async def delete_task(
    task_id: str,
    db: AsyncSession = Depends(get_db)
):
    """
    Delete an analysis task and all its results.
    
    This will permanently remove the task and all associated analysis data.
    """
    try:
        # Query task
        result = await db.execute(
            select(AnalysisTask).where(AnalysisTask.id == task_id)
        )
        task = result.scalar_one_or_none()
        
        if not task:
            raise HTTPException(status_code=404, detail="Task not found")
        
        # Delete task (cascade will handle results and issues)
        await db.delete(task)
        await db.commit()
        
        logger.info("Deleted analysis task", task_id=task_id)
        
        return {"message": "Task deleted successfully"}
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to delete task", task_id=task_id, error=str(e))
        raise HTTPException(status_code=500, detail="Failed to delete task")


@router.get("/health", response_model=HealthCheckResponse)
async def health_check():
    """
    Health check endpoint for monitoring service status.
    
    Returns the current status of the application and its dependencies.
    """
    try:
        services = {
            "api": "healthy",
            "database": "healthy",  # TODO: Add actual DB health check
            "redis": "healthy",     # TODO: Add actual Redis health check
            "celery": "healthy"     # TODO: Add actual Celery health check
        }
        
        return HealthCheckResponse(
            status="healthy",
            timestamp=datetime.utcnow(),
            version=settings.VERSION,
            services=services
        )
        
    except Exception as e:
        logger.error("Health check failed", error=str(e))
        raise HTTPException(status_code=503, detail="Service unhealthy")
