"""Application configuration using Pydantic Settings."""

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import List, Optional


class Settings(BaseSettings):
    """Application settings with environment variable support."""
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True
    )
    
    # Application Settings
    APP_NAME: str = Field(default="Code Review Agent", description="Application name")
    VERSION: str = Field(default="1.0.0", description="Application version")
    DEBUG: bool = Field(default=False, description="Debug mode")
    HOST: str = Field(default="0.0.0.0", description="Host to bind")
    PORT: int = Field(default=8000, description="Port to bind")
    
    # CORS Settings
    ALLOWED_ORIGINS: List[str] = Field(
        default=["http://localhost:3000", "http://localhost:8000"],
        description="Allowed CORS origins"
    )
    
    # Database Settings
    DATABASE_URL: str = Field(
        default="postgresql://postgres:password@localhost:5432/code_review_agent",
        description="PostgreSQL database URL"
    )
    
    # Redis Settings
    REDIS_URL: str = Field(
        default="redis://localhost:6379/0",
        description="Redis URL for Celery and caching"
    )
    
    # Neo4j Settings
    NEO4J_URI: str = Field(
        default="bolt://localhost:7687",
        description="Neo4j database URI"
    )
    NEO4J_USER: str = Field(default="neo4j", description="Neo4j username")
    NEO4J_PASSWORD: str = Field(default="password", description="Neo4j password")
    
    # Celery Settings
    CELERY_BROKER_URL: str = Field(
        default="redis://localhost:6379/0",
        description="Celery broker URL"
    )
    CELERY_RESULT_BACKEND: str = Field(
        default="redis://localhost:6379/0",
        description="Celery result backend URL"
    )
    
    # AI Provider Settings
    OPENAI_API_KEY: Optional[str] = Field(default=None, description="OpenAI API key")
    ANTHROPIC_API_KEY: Optional[str] = Field(default=None, description="Anthropic API key")
    OLLAMA_BASE_URL: str = Field(
        default="http://host.docker.internal:11434",
        description="Ollama base URL"
    )
    OLLAMA_MODEL: str = Field(
        default="llama3.1:8b",
        description="Ollama model to use (e.g., llama3.1:8b, llama3.1:70b, codellama:7b)"
    )
    
    # GitHub Settings
    GITHUB_TOKEN: Optional[str] = Field(default=None, description="GitHub personal access token")
    
    # Code Analysis Settings
    MAX_FILE_SIZE: int = Field(
        default=1024 * 1024,  # 1MB
        description="Maximum file size to analyze in bytes"
    )
    MAX_FILES_PER_PR: int = Field(
        default=50,
        description="Maximum number of files to analyze per PR"
    )
    SUPPORTED_LANGUAGES: List[str] = Field(
        default=["python", "javascript", "typescript", "java", "go", "rust"],
        description="Supported programming languages for analysis"
    )
    
    # Task Settings
    TASK_TIMEOUT: int = Field(
        default=900,  # 15 minutes for complex analysis
        description="Task timeout in seconds"
    )
    MAX_RETRIES: int = Field(
        default=3,
        description="Maximum number of task retries"
    )
    
    # Logging Settings
    LOG_LEVEL: str = Field(default="INFO", description="Logging level")
    LOG_FORMAT: str = Field(default="json", description="Log format (json|text)")
    
    # Agent Settings
    USE_AUTONOMOUS_AGENT: bool = Field(
        default=False,
        description="Use autonomous goal-oriented agent instead of file-wise agent"
    )
    
    @property
    def is_development(self) -> bool:
        """Check if running in development mode."""
        return self.DEBUG
    
    @property
    def database_url_sync(self) -> str:
        """Get synchronous database URL for SQLAlchemy."""
        return str(self.DATABASE_URL).replace("postgresql://", "postgresql+psycopg2://")
    
    @property
    def database_url_async(self) -> str:
        """Get asynchronous database URL for SQLAlchemy."""
        return str(self.DATABASE_URL).replace("postgresql://", "postgresql+asyncpg://")


# Global settings instance
settings = Settings()
