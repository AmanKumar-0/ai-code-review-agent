"""Result persistence utilities for saving analysis results."""

from typing import List, Dict, Any, Optional, Union
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError
import structlog

from app.models.database import AnalysisTask, AnalysisResult, CodeIssue, TaskStatus, IssueType, IssueSeverity
from app.modules.agents.base_agent import AgentResponse

logger = structlog.get_logger(__name__)


class ResultsPersister:
    """
    Utility class for persisting analysis results to database.
    
    This class handles the conversion and storage of AI agent analysis results
    into the database schema, with proper error handling and enum mapping.
    
    Attributes:
        db: SQLAlchemy database session
    """
    
    def __init__(self, db: Session) -> None:
        """
        Initialize the results persister.
        
        Args:
            db: SQLAlchemy database session for persistence operations
        """
        self.db = db
    
    def save_agent_response(self, task_id: str, agent_response: AgentResponse) -> bool:
        """
        Save agent response to database with comprehensive error handling.
        
        Args:
            task_id: Unique identifier for the analysis task
            agent_response: Response object from AI agent analysis
            
        Returns:
            bool: True if successfully saved, False otherwise
            
        Raises:
            SQLAlchemyError: If database operation fails
        """
        try:
            if not agent_response.success:
                logger.error(
                    "Cannot save failed agent response",
                    task_id=task_id,
                    error=agent_response.error
                )
                return False
            
            # Handle new simple agent response format
            if agent_response.result and isinstance(agent_response.result, str):
                return self._save_simple_result(task_id, agent_response.result, agent_response.metadata)
            
            # Handle legacy format with multiple results
            results_saved = 0
            for result_data in agent_response.results or []:
                if self._save_file_result(task_id, result_data):
                    results_saved += 1
            
            self.db.commit()
            logger.info(f"Saved {results_saved} analysis results for task {task_id}")
            return True
            
        except SQLAlchemyError as e:
            logger.error(f"Database error saving analysis results: {e}", task_id=task_id)
            self.db.rollback()
            return False
        except Exception as e:
            logger.error(f"Unexpected error saving analysis results: {e}", task_id=task_id)
            self.db.rollback()
            return False
    
    def _save_simple_result(
        self, 
        task_id: str, 
        result_text: str, 
        metadata: Optional[Dict[str, Any]] = None
    ) -> bool:
        """
        Save simple text result for new agent format.
        
        Args:
            task_id: Analysis task identifier
            result_text: Raw analysis result text
            metadata: Optional metadata dictionary
            
        Returns:
            bool: True if successfully saved, False otherwise
        """
        try:
            metadata = metadata or {}
            
            # Create a single AnalysisResult record for the entire review
            analysis_result = AnalysisResult(
                task_id=task_id,
                file_path="PR_SUMMARY",  # Special identifier for full PR analysis
                language="text",
                total_lines=len(result_text.split('\n')),
                lines_analyzed=metadata.get('files_analyzed', 0)
            )
            
            self.db.add(analysis_result)
            self.db.flush()  # Get the ID
            
            # Create a summary "issue" containing the full analysis
            summary_issue = CodeIssue(
                result_id=analysis_result.id,
                issue_type=IssueType.DOCUMENTATION.value,  # Use enum value
                severity=IssueSeverity.INFO.value,  # Use info severity
                line_number=0,
                column_number=0,
                title="Code Review Summary",
                description=result_text,
                suggestion="Review the detailed analysis above",
                code_snippet="",
                confidence_score=100,
                rule_id="FULL_REVIEW"
            )
            
            self.db.add(summary_issue)
            self.db.commit()
            
            logger.info(f"Saved simple analysis result for task {task_id}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to save simple result: {e}")
            return False
    
    def _save_file_result(self, task_id: str, result_data: Dict[str, Any]) -> bool:
        """Save a single file analysis result."""
        try:
            # Create AnalysisResult record
            analysis_result = AnalysisResult(
                task_id=task_id,
                file_path=result_data.get('file_path', 'unknown'),
                language=result_data.get('language', 'unknown'),
                total_lines=result_data.get('total_lines', 0),
                lines_analyzed=result_data.get('lines_analyzed', 0)
            )
            
            self.db.add(analysis_result)
            self.db.flush()  # Get the ID
            
            # Save issues for this file
            issues = result_data.get('issues', [])
            for issue_data in issues:
                self._save_code_issue(analysis_result.id, issue_data)
            
            return True
            
        except Exception as e:
            logger.error(f"Failed to save file result: {e}")
            return False
    
    def _map_issue_type(self, issue_type_str: str) -> str:
        """Map issue type string to valid enum value."""
        type_mapping = {
            'bug': IssueType.BUG.value,
            'bugs': IssueType.BUG.value,
            'style': IssueType.STYLE.value,
            'performance': IssueType.PERFORMANCE.value,
            'security': IssueType.SECURITY.value,
            'maintainability': IssueType.MAINTAINABILITY.value,
            'documentation': IssueType.DOCUMENTATION.value,
            'unknown': IssueType.MAINTAINABILITY.value,  # Default fallback
        }
        return type_mapping.get(issue_type_str.lower(), IssueType.MAINTAINABILITY.value)
    
    def _map_severity(self, severity_str: str) -> str:
        """Map severity string to valid enum value."""
        severity_mapping = {
            'low': IssueSeverity.LOW.value,
            'medium': IssueSeverity.MEDIUM.value,
            'high': IssueSeverity.HIGH.value,
            'critical': IssueSeverity.CRITICAL.value,
            'info': IssueSeverity.INFO.value,
            'unknown': IssueSeverity.LOW.value,  # Default fallback
        }
        return severity_mapping.get(severity_str.lower(), IssueSeverity.LOW.value)
    
    def _save_code_issue(self, result_id: int, issue_data: Dict[str, Any]) -> bool:
        """Save a single code issue."""
        try:
            code_issue = CodeIssue(
                result_id=result_id,
                issue_type=self._map_issue_type(issue_data.get('type', 'unknown')),
                severity=self._map_severity(issue_data.get('severity', 'low')),
                line_number=issue_data.get('line_number', 0),
                column_number=issue_data.get('column_number', 0),
                title=issue_data.get('title', ''),
                description=issue_data.get('description', ''),
                suggestion=issue_data.get('suggestion', ''),
                code_snippet=issue_data.get('code_snippet', ''),
                confidence_score=issue_data.get('confidence_score', 0),
                rule_id=issue_data.get('rule_id', '')
            )
            
            self.db.add(code_issue)
            return True
            
        except Exception as e:
            logger.error(f"Failed to save code issue: {e}")
            return False


def calculate_analysis_summary(agent_response: AgentResponse) -> Dict[str, Any]:
    """Calculate summary statistics from agent response."""
    if not agent_response.success:
        return {
            "files_analyzed": 0,
            "total_issues": 0,
            "critical_issues": 0,
            "high_issues": 0,
            "medium_issues": 0,
            "low_issues": 0
        }
    
    # Handle new simple agent format
    if agent_response.result and isinstance(agent_response.result, str):
        metadata = agent_response.metadata or {}
        
        # Extract basic stats from result text or metadata
        result_text = agent_response.result.lower()
        
        # Simple pattern matching to estimate issue counts
        critical_count = result_text.count('critical') + result_text.count('severe')
        high_count = result_text.count('high priority') + result_text.count('high severity')
        medium_count = result_text.count('medium') + result_text.count('moderate')
        low_count = result_text.count('low') + result_text.count('minor')
        
        return {
            "files_analyzed": metadata.get('files_analyzed', 1),
            "total_issues": critical_count + high_count + medium_count + low_count,
            "critical_issues": critical_count,
            "high_issues": high_count,
            "medium_issues": medium_count,
            "low_issues": low_count
        }
    
    # Handle legacy format
    if not agent_response.results:
        return {
            "files_analyzed": 0,
            "total_issues": 0,
            "critical_issues": 0,
            "high_issues": 0,
            "medium_issues": 0,
            "low_issues": 0
        }
    
    files_analyzed = len(agent_response.results)
    total_issues = 0
    severity_counts = {"critical": 0, "high": 0, "medium": 0, "low": 0}
    
    for result in agent_response.results:
        issues = result.get('issues', [])
        total_issues += len(issues)
        
        for issue in issues:
            severity = issue.get('severity', 'low')
            if severity in severity_counts:
                severity_counts[severity] += 1
    
    return {
        "files_analyzed": files_analyzed,
        "total_issues": total_issues,
        "critical_issues": severity_counts["critical"],
        "high_issues": severity_counts["high"],
        "medium_issues": severity_counts["medium"],
        "low_issues": severity_counts["low"]
    }
