"""Tool schema definitions for the intelligence module."""

from typing import Dict, Any
from pydantic import BaseModel


class ToolInfo(BaseModel):
    """Information about a tool."""
    id: str
    name: str
    description: str


class ToolInfoWithParameters(BaseModel):
    """Tool information with parameter schema."""
    id: str
    name: str
    description: str
    args_schema: Dict[str, Any]
