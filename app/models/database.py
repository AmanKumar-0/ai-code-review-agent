"""Database models for the application."""

from sqlalchemy import Column, Integer, String, Text, DateTime, JSON, Boolean, ForeignKey, Enum
from sqlalchemy.orm import relationship
from enum import Enum as PyEnum
from app.core.database import Base
import uuid
from sqlalchemy.sql import func



class TaskStatus(PyEnum):
    """Task status enumeration."""
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class IssueType(PyEnum):
    """Code issue type enumeration."""
    BUG = "bug"
    STYLE = "style"  
    PERFORMANCE = "performance"
    SECURITY = "security"
    MAINTAINABILITY = "maintainability"
    DOCUMENTATION = "documentation"


class IssueSeverity(PyEnum):
    """Issue severity enumeration."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"
    INFO = "info"  # Add info severity for documentation and summaries


class AnalysisTask(Base):
    """Analysis task model."""
    
    __tablename__ = "analysis_tasks"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    repo_url = Column(String, nullable=False, index=True)
    pr_number = Column(Integer, nullable=False, index=True)
    status = Column(Enum(TaskStatus), default=TaskStatus.PENDING, nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    error_message = Column(Text, nullable=True)
    progress = Column(Integer, default=0, nullable=False)  # 0-100
    task_metadata = Column(JSON, default=dict, nullable=False)
    
    # Relationships
    results = relationship("AnalysisResult", back_populates="task", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<AnalysisTask(id={self.id}, repo={self.repo_url}, pr={self.pr_number}, status={self.status})>"


class AnalysisResult(Base):
    """Analysis result model."""
    
    __tablename__ = "analysis_results"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    task_id = Column(String, ForeignKey("analysis_tasks.id"), nullable=False, index=True)
    file_path = Column(String, nullable=False, index=True)
    language = Column(String, nullable=True, index=True)
    total_lines = Column(Integer, nullable=True)
    lines_analyzed = Column(Integer, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    
    # Relationships
    task = relationship("AnalysisTask", back_populates="results")
    issues = relationship("CodeIssue", back_populates="result", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<AnalysisResult(id={self.id}, task_id={self.task_id}, file={self.file_path})>"


class CodeIssue(Base):
    """Code issue model."""
    
    __tablename__ = "code_issues"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    result_id = Column(String, ForeignKey("analysis_results.id"), nullable=False, index=True)
    issue_type = Column(Enum(IssueType), nullable=False, index=True)
    severity = Column(Enum(IssueSeverity), nullable=False, index=True)
    line_number = Column(Integer, nullable=True, index=True)
    column_number = Column(Integer, nullable=True)
    title = Column(String, nullable=False)
    description = Column(Text, nullable=False)
    suggestion = Column(Text, nullable=True)
    code_snippet = Column(Text, nullable=True)
    confidence_score = Column(Integer, default=100, nullable=False)  # 0-100
    rule_id = Column(String, nullable=True, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    
    # Relationships
    result = relationship("AnalysisResult", back_populates="issues")
    
    def __repr__(self):
        return f"<CodeIssue(id={self.id}, type={self.issue_type}, severity={self.severity}, line={self.line_number})>"


class Repository(Base):
    """Repository model for caching repository information."""
    
    __tablename__ = "repositories"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    url = Column(String, unique=True, nullable=False, index=True)
    name = Column(String, nullable=False, index=True)
    owner = Column(String, nullable=False, index=True)
    description = Column(Text, nullable=True)
    language = Column(String, nullable=True, index=True)
    stars = Column(Integer, default=0, nullable=False)
    forks = Column(Integer, default=0, nullable=False)
    is_private = Column(Boolean, default=False, nullable=False)
    last_analyzed = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    
    def __repr__(self):
        return f"<Repository(id={self.id}, name={self.name}, owner={self.owner})>"


class PullRequest(Base):
    """Pull request model for caching PR information."""
    
    __tablename__ = "pull_requests"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    repository_id = Column(String, ForeignKey("repositories.id"), nullable=False, index=True)
    pr_number = Column(Integer, nullable=False, index=True)
    title = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    author = Column(String, nullable=False, index=True)
    base_branch = Column(String, nullable=False)
    head_branch = Column(String, nullable=False)
    state = Column(String, nullable=False, index=True)  # open, closed, merged
    files_changed = Column(Integer, default=0, nullable=False)
    additions = Column(Integer, default=0, nullable=False)
    deletions = Column(Integer, default=0, nullable=False)
    last_analyzed = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    
    # Relationships
    repository = relationship("Repository")
    
    def __repr__(self):
        return f"<PullRequest(id={self.id}, pr_number={self.pr_number}, title={self.title})>"
