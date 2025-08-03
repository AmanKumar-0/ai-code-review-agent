"""Tool service for managing all intelligence tools."""

from typing import Dict, List, Any, Callable
from sqlalchemy.orm import Session
import structlog

from .tool_schema import ToolInfo, ToolInfoWithParameters
from .kg_based_tools.ask_knowledge_graph_queries_tool import (
    create_knowledge_graph_query_tool
)
from .code_analysis_tools.code_analysis_tool import (
    create_code_analysis_tool,
    create_security_analysis_tool,
    create_performance_analysis_tool
)

logger = structlog.get_logger(__name__)


class ToolService:
    """Service for managing and providing access to all intelligence tools."""
    
    def __init__(self, db: Session):
        self.db = db
        self.tools = self._initialize_tools()
        logger.info(f"ToolService initialized with {len(self.tools)} tools")
    
    def _initialize_tools(self) -> Dict[str, Any]:
        """Initialize all available tools."""
        tools = {}
        
        try:
            # Knowledge Graph Tools
            tools["ask_knowledge_graph_queries"] = create_knowledge_graph_query_tool(self.db)
            
            # Code Analysis Tools
            tools["analyze_code_file"] = create_code_analysis_tool(self.db)
            tools["analyze_code_security"] = create_security_analysis_tool(self.db)
            tools["analyze_code_performance"] = create_performance_analysis_tool(self.db)
            
            logger.info(f"Successfully initialized {len(tools)} tools")
            
        except Exception as e:
            logger.error(f"Failed to initialize some tools: {e}")
        
        return tools
    
    def get_tool(self, tool_name: str) -> Any:
        """Get a specific tool by name."""
        tool = self.tools.get(tool_name)
        if not tool:
            logger.warning(f"Tool '{tool_name}' not found")
        return tool
    
    def get_tools(self, tool_names: List[str]) -> List[Any]:
        """Get multiple tools by names."""
        tools = []
        for tool_name in tool_names:
            tool = self.get_tool(tool_name)
            if tool:
                tools.append(tool)
        return tools
    
    def get_all_tools(self) -> Dict[str, Any]:
        """Get all available tools."""
        return self.tools.copy()
    
    def list_tools(self) -> List[ToolInfo]:
        """List all available tools with basic info."""
        return [
            ToolInfo(
                id=tool_id,
                name=getattr(tool, 'name', tool_id),
                description=getattr(tool, 'description', f'Tool: {tool_id}')
            )
            for tool_id, tool in self.tools.items()
        ]
    
    def list_tools_with_parameters(self) -> Dict[str, ToolInfoWithParameters]:
        """List all tools with their parameter schemas."""
        result = {}
        
        for tool_id, tool in self.tools.items():
            try:
                # Try to get schema information
                args_schema = {}
                if hasattr(tool, '__annotations__'):
                    # For functions with type hints
                    args_schema = getattr(tool, '__annotations__', {})
                elif hasattr(tool, '__call__') and hasattr(tool.__call__, '__annotations__'):
                    # For callable objects
                    args_schema = getattr(tool.__call__, '__annotations__', {})
                
                result[tool_id] = ToolInfoWithParameters(
                    id=tool_id,
                    name=getattr(tool, 'name', tool_id),
                    description=getattr(tool, 'description', f'Tool: {tool_id}'),
                    args_schema=args_schema
                )
                
            except Exception as e:
                logger.warning(f"Could not get parameter schema for tool {tool_id}: {e}")
                result[tool_id] = ToolInfoWithParameters(
                    id=tool_id,
                    name=getattr(tool, 'name', tool_id),
                    description=getattr(tool, 'description', f'Tool: {tool_id}'),
                    args_schema={}
                )
        
        return result
    
    def get_code_review_tools(self) -> List[Any]:
        """Get tools specifically useful for code review."""
        code_review_tool_names = [
            "analyze_code_file",
            "analyze_code_security",
            "analyze_code_performance",
            "ask_knowledge_graph_queries"
        ]
        return self.get_tools(code_review_tool_names)
    
    def get_security_tools(self) -> List[Any]:
        """Get tools specifically for security analysis."""
        security_tool_names = [
            "analyze_code_security",
            "ask_knowledge_graph_queries"
        ]
        return self.get_tools(security_tool_names)
    
    def get_performance_tools(self) -> List[Any]:
        """Get tools specifically for performance analysis."""
        performance_tool_names = [
            "analyze_code_performance",
            "ask_knowledge_graph_queries"
        ]
        return self.get_tools(performance_tool_names)
    
    def close(self):
        """Clean up tool resources."""
        try:
            for tool_name, tool in self.tools.items():
                if hasattr(tool, 'close'):
                    tool.close()
            logger.info("ToolService resources cleaned up")
        except Exception as e:
            logger.error(f"Error cleaning up ToolService: {e}")


def create_tool_service(db: Session) -> ToolService:
    """Factory function to create a ToolService instance."""
    return ToolService(db)
