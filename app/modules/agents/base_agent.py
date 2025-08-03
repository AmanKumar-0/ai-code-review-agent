"""Base agent classes and interfaces."""

from abc import ABC, abstractmethod
from typing import Dict, List, Any, Optional, Union
from dataclasses import dataclass
from enum import Enum
import structlog

logger = structlog.get_logger(__name__)


class AgentType(Enum):
    """Types of agents available."""
    CODE_REVIEW = "code_review"
    SECURITY_FOCUSED = "security_focused"
    PERFORMANCE_FOCUSED = "performance_focused"
    ADAPTIVE = "adaptive"
    SIMPLE = "simple"
    FILE_WISE = "file_wise"


@dataclass
class AgentContext:
    """Context for agent execution."""
    pr_id: str
    repo_url: str
    pr_number: int
    files: Dict[str, str]  # file_path -> content
    additional_context: Optional[Dict[str, Any]] = None
    task_manager: Optional[Any] = None  # For status updates


@dataclass
class AgentResponse:
    """Response from agent execution."""
    success: bool
    result: Optional[str] = None  # Single result string
    results: Optional[List[Any]] = None  # Multiple results (for backwards compatibility)
    error: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None


class BaseAgent(ABC):
    """Base class for all agents."""
    
    def __init__(self, agent_type: AgentType):
        self.agent_type = agent_type
        self.logger = structlog.get_logger(f"{__name__}.{self.__class__.__name__}")
    
    @abstractmethod
    async def execute(self, context: AgentContext) -> AgentResponse:
        """Execute the agent with the given context."""
        pass
    
    @abstractmethod
    def close(self):
        """Clean up agent resources."""
        pass


class ToolBasedAgent(BaseAgent):
    """Base class for agents that use tools."""
    
    def __init__(self, agent_type: AgentType, tools: List[Any]):
        super().__init__(agent_type)
        self.tools = {tool.name: tool for tool in tools}
        self.logger.info(f"Initialized {agent_type.value} agent with {len(tools)} tools")
    
    def get_tool(self, tool_name: str) -> Any:
        """Get a tool by name."""
        return self.tools.get(tool_name)
    
    def has_tool(self, tool_name: str) -> bool:
        """Check if agent has a specific tool."""
        return tool_name in self.tools
