"""Response building utilities for API responses."""

from typing import List, Set, Dict, Any
from sqlalchemy.orm import Session
from sqlalchemy import select

from app.models.database import AnalysisTask, AnalysisResult, CodeIssue, TaskStatus
from app.models.schemas import (
    AnalysisResponse,
    FileAnalysisResponse,
    CodeIssueResponse,
    AnalysisSummary
)


class ResponseBuilder:
    """Utility class for building API responses from database data."""
    
    def __init__(self, db: Session):
        self.db = db
    
    async def build_analysis_response(self, task_id: str) -> AnalysisResponse:
        """Build complete analysis response for a task."""
        # Get task
        task = await self._get_task(task_id)
        if not task:
            raise ValueError(f"Task {task_id} not found")
        
        if task.status != TaskStatus.COMPLETED:
            raise ValueError(f"Task is not completed (status: {task.status})")
        
        # Get results and build response
        results = await self._get_analysis_results(task_id)
        files, summary = await self._build_files_and_summary(results)
        
        return AnalysisResponse(
            task_id=task.id,
            status=task.status,
            repo_url=task.repo_url,
            pr_number=task.pr_number,
            progress=task.progress,
            created_at=task.created_at,
            updated_at=task.updated_at,
            started_at=task.started_at,
            completed_at=task.completed_at,
            error_message=task.error_message,
            files=files,
            summary=summary
        )
    
    async def _get_task(self, task_id: str) -> AnalysisTask:
        """Get task from database."""
        if hasattr(self.db, 'execute'):  # Async session
            result = await self.db.execute(
                select(AnalysisTask).where(AnalysisTask.id == task_id)
            )
            return result.scalar_one_or_none()
        else:  # Sync session
            return self.db.query(AnalysisTask).filter(AnalysisTask.id == task_id).first()
    
    async def _get_analysis_results(self, task_id: str) -> List[AnalysisResult]:
        """Get analysis results for a task."""
        if hasattr(self.db, 'execute'):  # Async session
            result = await self.db.execute(
                select(AnalysisResult).where(AnalysisResult.task_id == task_id)
            )
            return result.scalars().all()
        else:  # Sync session
            return self.db.query(AnalysisResult).filter(AnalysisResult.task_id == task_id).all()
    
    async def _get_issues_for_result(self, result_id: int) -> List[CodeIssue]:
        """Get issues for a specific result."""
        if hasattr(self.db, 'execute'):  # Async session
            result = await self.db.execute(
                select(CodeIssue).where(CodeIssue.result_id == result_id)
            )
            return result.scalars().all()
        else:  # Sync session
            return self.db.query(CodeIssue).filter(CodeIssue.result_id == result_id).all()
    
    async def _build_files_and_summary(self, results: List[AnalysisResult]) -> tuple[List[FileAnalysisResponse], AnalysisSummary]:
        """Build file responses and summary from results."""
        files = []
        total_issues = 0
        issues_by_severity = {"critical": 0, "high": 0, "medium": 0, "low": 0}
        issues_by_type = {}
        languages_analyzed: Set[str] = set()
        
        for result in results:
            # Get issues for this result
            issues = await self._get_issues_for_result(result.id)
            
            # Convert issues to response models
            issue_responses = []
            for issue in issues:
                issue_responses.append(CodeIssueResponse(
                    id=issue.id,
                    issue_type=issue.issue_type,
                    severity=issue.severity,
                    line_number=issue.line_number,
                    column_number=issue.column_number,
                    title=issue.title,
                    description=issue.description,
                    suggestion=issue.suggestion,
                    code_snippet=issue.code_snippet,
                    confidence_score=issue.confidence_score,
                    rule_id=issue.rule_id
                ))
                
                # Update statistics
                total_issues += 1
                issues_by_severity[issue.severity.value] += 1
                issue_type = issue.issue_type.value
                issues_by_type[issue_type] = issues_by_type.get(issue_type, 0) + 1
            
            # Add language
            if result.language:
                languages_analyzed.add(result.language)
            
            # Create file response
            files.append(FileAnalysisResponse(
                file_path=result.file_path,
                language=result.language,
                total_lines=result.total_lines,
                lines_analyzed=result.lines_analyzed,
                issues=issue_responses
            ))
        
        # Build summary
        summary = AnalysisSummary(
            total_files=len(results),
            total_issues=total_issues,
            critical_issues=issues_by_severity["critical"],
            high_issues=issues_by_severity["high"],
            medium_issues=issues_by_severity["medium"],
            low_issues=issues_by_severity["low"],
            issues_by_type=issues_by_type,
            languages_analyzed=list(languages_analyzed)
        )
        
        return files, summary
