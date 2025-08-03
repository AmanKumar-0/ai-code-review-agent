"""Enhanced error handling utilities for code review agent."""

import functools
import traceback
from typing import Any, Callable, Dict, Optional, Type, TypeVar, Union
from enum import Enum
import structlog
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

logger = structlog.get_logger(__name__)

T = TypeVar('T')


class ErrorCategory(Enum):
    """Categories of errors for better handling and reporting."""
    DATABASE = "database"
    NETWORK = "network"
    VALIDATION = "validation"
    PROCESSING = "processing"
    AUTHENTICATION = "authentication"
    RATE_LIMIT = "rate_limit"
    RESOURCE = "resource"
    CONFIGURATION = "configuration"


class CodeReviewError(Exception):
    """Base exception for code review operations."""
    
    def __init__(
        self,
        message: str,
        category: ErrorCategory,
        details: Optional[Dict[str, Any]] = None,
        original_error: Optional[Exception] = None
    ):
        super().__init__(message)
        self.message = message
        self.category = category
        self.details = details or {}
        self.original_error = original_error
        
    def to_dict(self) -> Dict[str, Any]:
        """Convert error to dictionary for API responses."""
        return {
            "error": self.message,
            "category": self.category.value,
            "details": self.details,
            "original_error": str(self.original_error) if self.original_error else None
        }


class DatabaseError(CodeReviewError):
    """Database-related errors."""
    
    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None, original_error: Optional[Exception] = None):
        super().__init__(message, ErrorCategory.DATABASE, details, original_error)


class ProcessingError(CodeReviewError):
    """Processing-related errors."""
    
    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None, original_error: Optional[Exception] = None):
        super().__init__(message, ErrorCategory.PROCESSING, details, original_error)


class ValidationError(CodeReviewError):
    """Validation-related errors."""
    
    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None, original_error: Optional[Exception] = None):
        super().__init__(message, ErrorCategory.VALIDATION, details, original_error)


class NetworkError(CodeReviewError):
    """Network-related errors."""
    
    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None, original_error: Optional[Exception] = None):
        super().__init__(message, ErrorCategory.NETWORK, details, original_error)


def handle_database_errors(
    operation_name: str = "database operation",
    reraise: bool = True
) -> Callable:
    """Decorator for handling database errors consistently."""
    
    def decorator(func: Callable[..., T]) -> Callable[..., Union[T, None]]:
        @functools.wraps(func)
        def wrapper(*args, **kwargs) -> Union[T, None]:
            try:
                return func(*args, **kwargs)
            except SQLAlchemyError as e:
                error_details = {
                    "operation": operation_name,
                    "function": func.__name__,
                    "args_count": len(args),
                    "kwargs_keys": list(kwargs.keys())
                }
                
                logger.error(
                    f"Database error in {operation_name}",
                    error=str(e),
                    details=error_details,
                    stack_trace=traceback.format_exc()
                )
                
                if reraise:
                    raise DatabaseError(
                        f"Database operation failed: {operation_name}",
                        details=error_details,
                        original_error=e
                    ) from e
                return None
                
            except Exception as e:
                error_details = {
                    "operation": operation_name,
                    "function": func.__name__,
                    "error_type": type(e).__name__
                }
                
                logger.error(
                    f"Unexpected error in {operation_name}",
                    error=str(e),
                    details=error_details,
                    stack_trace=traceback.format_exc()
                )
                
                if reraise:
                    raise ProcessingError(
                        f"Unexpected error in {operation_name}: {str(e)}",
                        details=error_details,
                        original_error=e
                    ) from e
                return None
                
        return wrapper
    return decorator


def handle_processing_errors(
    operation_name: str = "processing operation",
    fallback_value: Any = None,
    reraise: bool = False
) -> Callable:
    """Decorator for handling processing errors with fallback values."""
    
    def decorator(func: Callable[..., T]) -> Callable[..., Union[T, Any]]:
        @functools.wraps(func)
        def wrapper(*args, **kwargs) -> Union[T, Any]:
            try:
                return func(*args, **kwargs)
            except (FileNotFoundError, PermissionError) as e:
                error_details = {
                    "operation": operation_name,
                    "function": func.__name__,
                    "error_type": type(e).__name__
                }
                
                logger.warning(
                    f"Resource error in {operation_name}",
                    error=str(e),
                    details=error_details
                )
                
                if reraise:
                    raise ProcessingError(
                        f"Resource error in {operation_name}: {str(e)}",
                        details=error_details,
                        original_error=e
                    ) from e
                return fallback_value
                
            except Exception as e:
                error_details = {
                    "operation": operation_name,
                    "function": func.__name__,
                    "error_type": type(e).__name__
                }
                
                logger.error(
                    f"Processing error in {operation_name}",
                    error=str(e),
                    details=error_details,
                    stack_trace=traceback.format_exc()
                )
                
                if reraise:
                    raise ProcessingError(
                        f"Processing failed in {operation_name}: {str(e)}",
                        details=error_details,
                        original_error=e
                    ) from e
                return fallback_value
                
        return wrapper
    return decorator


def safe_database_operation(
    db_session: Session,
    operation_name: str = "database operation"
) -> Callable:
    """Context manager decorator for safe database operations with rollback."""
    
    def decorator(func: Callable[..., T]) -> Callable[..., Union[T, None]]:
        @functools.wraps(func)
        def wrapper(*args, **kwargs) -> Union[T, None]:
            try:
                result = func(*args, **kwargs)
                db_session.commit()
                return result
            except Exception as e:
                db_session.rollback()
                
                error_details = {
                    "operation": operation_name,
                    "function": func.__name__,
                    "error_type": type(e).__name__
                }
                
                logger.error(
                    f"Database operation failed, rolled back: {operation_name}",
                    error=str(e),
                    details=error_details,
                    stack_trace=traceback.format_exc()
                )
                
                raise DatabaseError(
                    f"Database operation failed: {operation_name}",
                    details=error_details,
                    original_error=e
                ) from e
                
        return wrapper
    return decorator


def validate_input(
    validation_func: Callable[[Any], bool],
    error_message: str,
    details: Optional[Dict[str, Any]] = None
) -> Callable:
    """Decorator for input validation."""
    
    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        @functools.wraps(func)
        def wrapper(*args, **kwargs) -> T:
            # Validate based on the function signature
            if args and not validation_func(args[0]):
                raise ValidationError(
                    error_message,
                    details=details or {"function": func.__name__, "input": str(args[0])[:100]}
                )
            return func(*args, **kwargs)
        return wrapper
    return decorator


class ErrorTracker:
    """Track and analyze error patterns for monitoring."""
    
    def __init__(self):
        self.error_counts: Dict[str, int] = {}
        self.error_details: Dict[str, list] = {}
    
    def record_error(self, error: CodeReviewError) -> None:
        """Record an error for analysis."""
        category = error.category.value
        self.error_counts[category] = self.error_counts.get(category, 0) + 1
        
        if category not in self.error_details:
            self.error_details[category] = []
            
        self.error_details[category].append({
            "message": error.message,
            "details": error.details,
            "timestamp": structlog.get_logger().info("Error recorded", error=error.to_dict())
        })
    
    def get_error_summary(self) -> Dict[str, Any]:
        """Get summary of error patterns."""
        return {
            "total_errors": sum(self.error_counts.values()),
            "error_counts": self.error_counts,
            "most_common": max(self.error_counts.items(), key=lambda x: x[1]) if self.error_counts else None
        }


# Global error tracker instance
error_tracker = ErrorTracker()


def create_detailed_error_response(
    error: Exception,
    operation: str,
    context: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """Create a detailed error response for API endpoints."""
    
    if isinstance(error, CodeReviewError):
        error_tracker.record_error(error)
        return {
            "success": False,
            "error": error.to_dict(),
            "operation": operation,
            "context": context or {}
        }
    
    # Handle unexpected errors
    generic_error = ProcessingError(
        f"Unexpected error in {operation}",
        details={"error_type": type(error).__name__, "context": context or {}},
        original_error=error
    )
    
    error_tracker.record_error(generic_error)
    
    return {
        "success": False,
        "error": generic_error.to_dict(),
        "operation": operation,
        "context": context or {}
    }


# Convenience functions for common error scenarios
def database_not_available() -> DatabaseError:
    """Standard error for database unavailability."""
    return DatabaseError("Database is not available", {"retry_recommended": True})


def file_processing_failed(file_path: str, reason: str) -> ProcessingError:
    """Standard error for file processing failures."""
    return ProcessingError(
        f"File processing failed: {reason}",
        {"file_path": file_path, "reason": reason}
    )


def invalid_configuration(setting_name: str, value: Any) -> ValidationError:
    """Standard error for configuration issues."""
    return ValidationError(
        f"Invalid configuration for {setting_name}",
        {"setting": setting_name, "value": str(value), "fix_required": True}
    )


def github_api_error(operation: str, status_code: int) -> NetworkError:
    """Standard error for GitHub API issues."""
    return NetworkError(
        f"GitHub API error during {operation}",
        {"status_code": status_code, "operation": operation, "retry_recommended": True}
    )
