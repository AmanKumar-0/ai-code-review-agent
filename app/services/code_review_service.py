"""Service layer for coordinating code review operations."""

from typing import Optional
import structlog

from app.models.schemas import AnalyzePRRequest, TaskCreateResponse, AnalysisResponse
from app.models.database import AnalysisTask
from app.tasks.analysis_tasks import analyze_pr_task
from app.utils.response_builder import ResponseBuilder
from sqlalchemy.ext.asyncio import AsyncSession
from datetime import datetime

logger = structlog.get_logger(__name__)


class CodeReviewService:
    """Service for coordinating code review operations."""
    
    def __init__(self, db: AsyncSession):
        self.db = db
    
    async def create_analysis_task(self, request: AnalyzePRRequest) -> TaskCreateResponse:
        """Create a new analysis task and start background processing."""
        try:
            # Create task record
            task = await self._create_task_record(request)
            
            # Start background processing
            analyze_pr_task.delay(
                task_id=task.id,
                repo_url=str(request.repo_url),
                pr_number=request.pr_number,
                github_token=request.github_token
            )
            
            logger.info(
                "Created analysis task",
                task_id=task.id,
                repo_url=str(request.repo_url),
                pr_number=request.pr_number
            )
            
            return TaskCreateResponse(
                task_id=task.id,
                status=task.status
            )
            
        except Exception as e:
            logger.error("Failed to create analysis task", error=str(e))
            raise
    
    async def get_analysis_results(self, task_id: str) -> AnalysisResponse:
        """Get complete analysis results for a task."""
        try:
            response_builder = ResponseBuilder(self.db)
            return await response_builder.build_analysis_response(task_id)
            
        except Exception as e:
            logger.error("Failed to get analysis results", task_id=task_id, error=str(e))
            raise
    
    async def _create_task_record(self, request: AnalyzePRRequest) -> AnalysisTask:
        """Create and persist a new analysis task record."""
        task = AnalysisTask(
            repo_url=str(request.repo_url),
            pr_number=request.pr_number,
            task_metadata={
                "has_github_token": request.github_token is not None,
                "requested_at": datetime.utcnow().isoformat()
            }
        )
        
        self.db.add(task)
        await self.db.commit()
        await self.db.refresh(task)
        
        return task
