"""Knowledge graph query tool for code review."""

import asyncio
from typing import Dict, List, Any, Optional, Union
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field
import structlog

from app.modules.parsing.knowledge_graph.knowledge_graph_service import KnowledgeGraphService

logger = structlog.get_logger(__name__)


class QueryRequest(BaseModel):
    """Request for knowledge graph query."""
    pr_id: str = Field(description="The PR ID to query")
    query: str = Field(description="Natural language question to ask the knowledge graph")
    file_paths: Optional[List[str]] = Field(
        default=None, 
        description="Optional list of file paths to focus the query on"
    )


class KnowledgeGraphQueryInput(BaseModel):
    """Input schema for knowledge graph queries."""
    queries: List[str] = Field(
        description="A list of natural language questions to ask the knowledge graph"
    )
    pr_id: str = Field(description="The PR ID being analyzed")
    file_paths: Optional[List[str]] = Field(
        default=None,
        description="Optional list of file paths to focus queries on"
    )


class KnowledgeGraphQueryTool:
    """Tool for querying the code knowledge graph."""
    
    name = "ask_knowledge_graph_queries"
    description = """Query the code knowledge graph using natural language questions.
    The knowledge graph contains information about every function, class, and file in the codebase.
    This tool allows asking multiple questions about the codebase in a single operation.
    
    Use this tool when you need to:
    - Understand code structure and relationships
    - Find dependencies between code entities
    - Get context about specific functions or classes
    - Analyze code complexity patterns
    
    :param queries: array, list of natural language questions to ask about the codebase.
    :param pr_id: string, the PR ID being analyzed.
    :param file_paths: array, optional list of file paths to focus queries on.
    
    example:
    {
        "queries": ["What does the UserService class do?", "How is authentication implemented?"],
        "pr_id": "pr_123",
        "file_paths": ["src/auth.py", "src/user_service.py"]
    }
    
    Returns list of query responses with relevant code information.
    """
    
    def __init__(self, db: Session):
        self.db = db
        self.kg_service = KnowledgeGraphService()
    
    async def ask_multiple_knowledge_graph_queries(
        self, queries: List[QueryRequest]
    ) -> Dict[str, Any]:
        """Process multiple knowledge graph queries."""
        
        async def process_query(query_request: QueryRequest) -> Dict[str, Any]:
            try:
                # Get file dependencies if specific files are mentioned
                if query_request.file_paths:
                    dependencies = []
                    for file_path in query_request.file_paths:
                        deps = self.kg_service.get_file_dependencies(
                            file_path, query_request.pr_id
                        )
                        dependencies.extend(deps)
                else:
                    # Get overall complexity analysis
                    dependencies = self.kg_service.analyze_code_complexity(query_request.pr_id)
                
                return {
                    "query": query_request.query,
                    "pr_id": query_request.pr_id,
                    "file_paths": query_request.file_paths,
                    "dependencies": dependencies,
                    "status": "success"
                }
                
            except Exception as e:
                logger.error(f"Failed to process query: {e}")
                return {
                    "query": query_request.query,
                    "pr_id": query_request.pr_id,
                    "error": str(e),
                    "status": "failed"
                }
        
        tasks = [process_query(query) for query in queries]
        results = await asyncio.gather(*tasks)
        
        return {
            "results": results,
            "total_queries": len(queries),
            "successful_queries": len([r for r in results if r.get("status") == "success"])
        }
    
    def __call__(
        self, queries: List[str], pr_id: str, file_paths: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """
        Query the code knowledge graph using multiple natural language questions.
        
        The knowledge graph contains information about every function, class, and file
        in the codebase. This method allows asking multiple questions about the
        codebase in a single operation.
        
        Args:
            queries: A list of natural language questions that the user 
                wants to ask the knowledge graph. Each question should be clear and concise,
                related to the codebase.
            pr_id: The ID of the PR being analyzed.
            file_paths: Optional list of file paths to focus queries on.
        
        Returns:
            Dict with query results and metadata.
        """
        try:
            query_list = [
                QueryRequest(query=query, pr_id=pr_id, file_paths=file_paths)
                for query in queries
            ]
            
            return asyncio.run(self.ask_multiple_knowledge_graph_queries(query_list))
            
        except Exception as e:
            logger.error(f"Knowledge graph query failed: {e}")
            return {
                "error": str(e),
                "results": [],
                "total_queries": len(queries),
                "successful_queries": 0
            }


def create_knowledge_graph_query_tool(db: Session) -> KnowledgeGraphQueryTool:
    """Factory function to create the knowledge graph query tool."""
    return KnowledgeGraphQueryTool(db)
