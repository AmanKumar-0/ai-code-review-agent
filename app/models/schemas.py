"""Pydantic schemas for API request/response models."""

from typing import List, Optional, Dict, Any
from datetime import datetime
from enum import Enum
from pydantic import BaseModel, Field, HttpUrl, validator


class TaskStatus(str, Enum):
    """Task status enumeration."""
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class IssueType(str, Enum):
    """Code issue type enumeration."""
    BUG = "bug"
    STYLE = "style"
    PERFORMANCE = "performance"
    SECURITY = "security"
    MAINTAINABILITY = "maintainability"
    DOCUMENTATION = "documentation"


class IssueSeverity(str, Enum):
    """Issue severity enumeration."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"
    INFO = "info"  # Add missing INFO severity for documentation


# Request Models
class AnalyzePRRequest(BaseModel):
    """Request model for PR analysis."""    
    repo_url: HttpUrl = Field(..., description="GitHub repository URL")
    pr_number: int = Field(..., gt=0, description="Pull request number")
    github_token: Optional[str] = Field(None, description="GitHub personal access token") 
    @validator('repo_url')
    @classmethod
    def validate_github_url(cls, v):
        """Validate that the URL is a GitHub repository URL."""
        url_str = str(v)
        if not url_str.startswith(('https://github.com/', 'http://github.com/')):
            raise ValueError('Must be a GitHub repository URL')
        return v
    class Config:
        json_schema_extra = {
            "example": {
                "repo_url": "https://github.com/owner/repository",
                "pr_number": 123,
                "github_token": "ghp_xxxxxxxxxxxxxxxxxxxx"
            }
        }


# Response Models
class CodeIssueResponse(BaseModel):
    """Response model for code issues."""
    
    id: str
    issue_type: IssueType
    severity: IssueSeverity
    line_number: Optional[int] = None
    column_number: Optional[int] = None
    title: str
    description: str
    suggestion: Optional[str] = None
    code_snippet: Optional[str] = None
    confidence_score: int = Field(..., ge=0, le=100)
    rule_id: Optional[str] = None
    
    class Config:
        orm_mode = True


class FileAnalysisResponse(BaseModel):
    """Response model for file analysis results."""
    
    file_path: str
    language: Optional[str] = None
    total_lines: Optional[int] = None
    lines_analyzed: Optional[int] = None
    issues: List[CodeIssueResponse] = []
    class Config:
        orm_mode = True


class AnalysisSummary(BaseModel):
    """Analysis summary model."""
    total_files: int = 0
    total_issues: int = 0
    critical_issues: int = 0
    high_issues: int = 0
    medium_issues: int = 0
    low_issues: int = 0
    issues_by_type: Dict[str, int] = {}
    languages_analyzed: List[str] = []


class AnalysisResponse(BaseModel):
    """Response model for complete analysis results."""
    task_id: str
    status: TaskStatus
    repo_url: str
    pr_number: int
    progress: int = Field(..., ge=0, le=100)
    created_at: datetime
    updated_at: datetime
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    error_message: Optional[str] = None
    files: List[FileAnalysisResponse] = []
    summary: AnalysisSummary
    
    class Config:
        orm_mode = True


class TaskStatusResponse(BaseModel):
    """Response model for task status."""
    
    task_id: str
    status: TaskStatus
    progress: int = Field(..., ge=0, le=100)
    created_at: datetime
    updated_at: datetime
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    error_message: Optional[str] = None
    metadata: Dict[str, Any] = {}
    
    class Config:
        orm_mode = True


class TaskCreateResponse(BaseModel):
    """Response model for task creation."""
    
    task_id: str
    status: TaskStatus
    message: str = "Analysis task created successfully"
    
    class Config:
        schema_extra = {
            "example": {
                "task_id": "abc123-def456-ghi789",
                "status": "pending",
                "message": "Analysis task created successfully"
            }
        }


class HealthCheckResponse(BaseModel):
    """Response model for health check."""
    
    status: str = "healthy"
    timestamp: datetime
    version: str = "1.0.0"
    services: Dict[str, str] = {}


class ErrorResponse(BaseModel):
    """Response model for errors."""
    
    error: str
    status_code: int
    details: Optional[Dict[str, Any]] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    
    class Config:
        schema_extra = {
            "example": {
                "error": "Task not found",
                "status_code": 404,
                "details": {"task_id": "invalid-task-id"},
                "timestamp": "2023-01-01T00:00:00Z"
            }
        }