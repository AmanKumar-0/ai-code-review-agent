"""Code analysis tool for security, performance, and bug detection."""

import asyncio
import time
from typing import Dict, List, Any, Optional
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field
import structlog

from app.modules.parsing.tree_sitter_parser import TreeSitterParser, ParsedFile
from app.modules.intelligence.inference_service import (
    InferenceService, 
    AnalysisType, 
    AnalysisResult, 
    CodeIssue
)

logger = structlog.get_logger(__name__)


class CodeAnalysisInput(BaseModel):
    """Input schema for code analysis."""
    file_path: str = Field(description="Path to the file to analyze")
    content: str = Field(description="Content of the file to analyze")
    analysis_types: List[str] = Field(
        description="Types of analysis to perform: security, performance, bugs, style, maintainability, documentation"
    )
    pr_context: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Optional PR context for better analysis"
    )


class CodeAnalysisTool:
    """Tool for analyzing code for various types of issues."""
    
    name = "analyze_code_file"
    description = """Analyze a code file for security, performance, bugs, style, and other issues.
    
    This tool performs comprehensive code analysis using AI-powered inference to detect:
    - Security vulnerabilities (SQL injection, XSS, authentication issues, etc.)
    - Performance bottlenecks (inefficient algorithms, memory leaks, etc.)
    - Potential bugs (null pointer dereferences, logic errors, etc.)
    - Code style and formatting issues
    - Maintainability concerns
    - Documentation gaps
    
    Use this tool when you need to:
    - Review code changes for quality and security
    - Identify potential issues before deployment
    - Get specific recommendations for code improvements
    - Analyze code structure and patterns
    
    Args:
        file_path: Path to the file being analyzed
        content: The actual file content to analyze
        analysis_types: List of analysis types to perform (security, performance, bugs, style, maintainability, documentation)
        pr_context: Optional context about the PR for better analysis
    
    Returns:
        Detailed analysis results with issues, suggestions, and metrics
    """
    
    def __init__(self, db: Session):
        self.db = db
        self.parser = TreeSitterParser()
        self.inference_service = InferenceService()
    
    async def analyze_code_async(
        self,
        file_path: str,
        content: str,
        analysis_types: List[str],
        pr_context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Async code analysis implementation."""
        start_time = time.time()
        
        try:
            # Parse the file first
            parsed_file = self.parser.parse_file(file_path, content)
            
            if not parsed_file:
                return {
                    "success": False,
                    "error": f"Failed to parse file: {file_path}",
                    "analysis_time": time.time() - start_time
                }
            
            # Convert string analysis types to AnalysisType enums
            analysis_type_enums = []
            type_mapping = {
                "security": AnalysisType.SECURITY,
                "performance": AnalysisType.PERFORMANCE,
                "bugs": AnalysisType.BUGS,
                "style": AnalysisType.STYLE,
                "maintainability": AnalysisType.MAINTAINABILITY,
                "documentation": AnalysisType.DOCUMENTATION,
            }
            
            for analysis_type in analysis_types:
                if analysis_type.lower() in type_mapping:
                    analysis_type_enums.append(type_mapping[analysis_type.lower()])
                else:
                    logger.warning(f"Unknown analysis type: {analysis_type}")
            
            if not analysis_type_enums:
                # Default to all types if none specified or valid
                analysis_type_enums = list(AnalysisType)
            
            # Run the analysis
            result = await self.inference_service.analyze_file(
                parsed_file, analysis_type_enums, pr_context
            )
            
            # Convert result to dictionary format
            return {
                "success": True,
                "file_path": result.file_path,
                "language": result.language,
                "issues": [
                    {
                        "type": issue.type.value,
                        "severity": issue.severity,
                        "line_number": issue.line_number,
                        "column_number": issue.column_number,
                        "title": issue.title,
                        "description": issue.description,
                        "suggestion": issue.suggestion,
                        "confidence_score": issue.confidence_score,
                        "rule_id": issue.rule_id,
                        "code_snippet": issue.code_snippet,
                    }
                    for issue in result.issues
                ],
                "metrics": result.metrics,
                "summary": result.summary,
                "analysis_time": time.time() - start_time,
                "analysis_types": analysis_types
            }
            
        except Exception as e:
            logger.error(f"Code analysis failed for {file_path}: {e}")
            return {
                "success": False,
                "error": str(e),
                "file_path": file_path,
                "analysis_time": time.time() - start_time
            }
    
    def __call__(
        self,
        file_path: str,
        content: str,
        analysis_types: List[str],
        pr_context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Analyze a code file for various types of issues.
        
        Args:
            file_path: Path to the file being analyzed
            content: The actual file content to analyze
            analysis_types: List of analysis types to perform 
                (security, performance, bugs, style, maintainability, documentation)
            pr_context: Optional context about the PR for better analysis
        
        Returns:
            Dict with analysis results including issues, metrics, and summary
        """
        try:
            # Check if we're in an async context
            try:
                loop = asyncio.get_running_loop()
                # We're in an async context, create a task but don't use asyncio.run()
                import concurrent.futures
                with concurrent.futures.ThreadPoolExecutor() as executor:
                    future = executor.submit(self._run_analysis_sync, file_path, content, analysis_types, pr_context)
                    return future.result(timeout=30)
            except RuntimeError:
                # No running loop, we can use asyncio.run()
                return asyncio.run(
                    self.analyze_code_async(file_path, content, analysis_types, pr_context)
                )
        except Exception as e:
            logger.error(f"Code analysis tool failed: {e}")
            return {
                "success": False,
                "error": str(e),
                "file_path": file_path,
                "analysis_time": 0
            }
    
    def _run_analysis_sync(self, file_path: str, content: str, analysis_types: List[str], pr_context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Run analysis in a new event loop."""
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            return loop.run_until_complete(
                self.analyze_code_async(file_path, content, analysis_types, pr_context)
            )
        finally:
            loop.close()


class SecurityAnalysisTool:
    """Specialized tool for security analysis."""
    
    name = "analyze_code_security"
    description = """Perform focused security analysis on code files.
    
    This tool specializes in detecting security vulnerabilities including:
    - SQL injection vulnerabilities
    - Cross-site scripting (XSS) issues
    - Authentication and authorization flaws
    - Input validation problems
    - Cryptographic weaknesses
    - Sensitive data exposure
    - CSRF vulnerabilities
    
    Use this tool when security is the primary concern.
    """
    
    def __init__(self, db: Session):
        self.db = db
        self.code_analysis_tool = CodeAnalysisTool(db)
    
    def __call__(
        self,
        file_path: str,
        content: str,
        pr_context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Perform security-focused analysis."""
        return self.code_analysis_tool(
            file_path=file_path,
            content=content,
            analysis_types=["security"],
            pr_context=pr_context
        )


class PerformanceAnalysisTool:
    """Specialized tool for performance analysis."""
    
    name = "analyze_code_performance"
    description = """Perform focused performance analysis on code files.
    
    This tool specializes in detecting performance issues including:
    - Inefficient algorithms and data structures
    - Memory leaks and resource management problems
    - Database query optimization opportunities
    - Caching improvement suggestions
    - Concurrency and parallelization opportunities
    
    Use this tool when performance optimization is the primary concern.
    """
    
    def __init__(self, db: Session):
        self.db = db
        self.code_analysis_tool = CodeAnalysisTool(db)
    
    def __call__(
        self,
        file_path: str,
        content: str,
        pr_context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Perform performance-focused analysis."""
        return self.code_analysis_tool(
            file_path=file_path,
            content=content,
            analysis_types=["performance"],
            pr_context=pr_context
        )


def create_code_analysis_tool(db: Session) -> CodeAnalysisTool:
    """Factory function to create the general code analysis tool."""
    return CodeAnalysisTool(db)


def create_security_analysis_tool(db: Session) -> SecurityAnalysisTool:
    """Factory function to create the security analysis tool."""
    return SecurityAnalysisTool(db)


def create_performance_analysis_tool(db: Session) -> PerformanceAnalysisTool:
    """Factory function to create the performance analysis tool."""
    return PerformanceAnalysisTool(db)
