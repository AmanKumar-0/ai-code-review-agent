"""
Hybrid AI agent that can switch between pydantic-ai and LangChain based on model capabilities.
Combines the adaptive strategy logic with backend flexibility.
"""
import asyncio
import time
from typing import Dict, List, Any, Optional, Union
from dataclasses import dataclass
from enum import Enum

from pydantic_ai import Agent, Tool
from pydantic_ai.models.openai import OpenAIModel
from pydantic_ai.models.anthropic import AnthropicModel
from pydantic_ai.providers.openai import OpenAIProvider
from pydantic_ai.providers.anthropic import AnthropicProvider
from pydantic import BaseModel
import structlog

from langchain_core.tools import StructuredTool
from langchain_community.chat_models import ChatOllama
from langchain.agents import initialize_agent, AgentType as LangChainAgentType

from app.core.config import settings
from app.modules.agents.base_agent import (
    BaseAgent, 
    AgentType, 
    AgentContext, 
    AgentResponse
)
from app.modules.intelligence.tools.tool_service import ToolService
from app.modules.parsing.tree_sitter_parser import TreeSitterParser, ParsedFile

logger = structlog.get_logger(__name__)


class AgentBackend(Enum):
    """Available agent backends."""
    PYDANTIC_AI = "pydantic_ai"
    LANGCHAIN = "langchain"


class ReviewStrategy(Enum):
    """Code review strategies based on PR characteristics."""
    QUICK = "quick"          # Small PRs, focus on critical issues
    THOROUGH = "thorough"    # Large PRs, comprehensive analysis
    SECURITY_FOCUSED = "security_focused"  # Security-sensitive changes
    PERFORMANCE_FOCUSED = "performance_focused"  # Performance-critical changes
    STYLE_FOCUSED = "style_focused"  # Documentation/style changes


@dataclass
class PRCharacteristics:
    """Characteristics of a pull request."""
    files_changed: int
    lines_added: int
    languages: List[str]
    has_tests: bool
    has_security_changes: bool
    has_performance_changes: bool
    is_documentation_only: bool


@dataclass
class ReviewContext:
    """Context for code review."""
    pr_id: str
    repo_url: str
    pr_number: int
    characteristics: PRCharacteristics
    strategy: ReviewStrategy
    priority_files: List[str]


class HybridCodeReviewAgent(BaseAgent):
    """
    Hybrid AI agent that combines adaptive strategy with backend flexibility.
    Automatically selects between pydantic-ai and LangChain based on model capabilities.
    Includes intelligent PR analysis and strategic review selection.
    """
    
    def __init__(self, tool_service: ToolService):
        """Initialize the hybrid agent."""
        super().__init__(AgentType.ADAPTIVE)
        
        self.tool_service = tool_service
        self.parser = TreeSitterParser()
        
        # Get available tools as dictionary for easy access
        self.available_tools = self.tool_service.get_all_tools()
        
        # Determine which backend to use
        self.backend = self._select_backend()
        
        if self.backend == AgentBackend.PYDANTIC_AI:
            self._setup_pydantic_agent()
        else:
            self._setup_langchain_agent()
        
        logger.info(f"Hybrid agent initialized with {self.backend.value} backend")
    
    def _select_backend(self) -> AgentBackend:
        """Select the appropriate backend based on available APIs and model capabilities."""
        
        # If we have commercial API keys, use pydantic-ai
        if settings.OPENAI_API_KEY or settings.ANTHROPIC_API_KEY:
            return AgentBackend.PYDANTIC_AI
        
        # For Ollama, check if the model supports function calling
        # Most open source models work better with LangChain's ReAct pattern
        return AgentBackend.LANGCHAIN
    
    def _setup_pydantic_agent(self):
        """Setup pydantic-ai agent."""
        # Get the model
        model = self._get_pydantic_model()
        
        # Create pydantic-ai tools
        pydantic_tools = self._create_pydantic_tools()
        
        # Initialize pydantic-ai agent
        self.pydantic_agent = Agent(
            model=model,
            tools=pydantic_tools,
            system_prompt=self._get_system_prompt(),
            retries=2
        )
    
    def _setup_langchain_agent(self, pr_id: str = None):
        """Setup LangChain agent with ReAct pattern."""
        # Get LangChain model
        llm = ChatOllama(
            model=settings.OLLAMA_MODEL or "llama3.1:8b",
            base_url=settings.OLLAMA_BASE_URL,
            temperature=0.1,
            num_ctx=4096  # Limit context window for smaller models
        )
        
        # Create LangChain tools with PR context
        langchain_tools = self._create_langchain_tools(pr_id)
        
        # Initialize LangChain agent with ReAct pattern
        self.langchain_agent = initialize_agent(
            tools=langchain_tools,
            llm=llm,
            agent=LangChainAgentType.STRUCTURED_CHAT_ZERO_SHOT_REACT_DESCRIPTION,
            verbose=True,
            max_iterations=5,
            handle_parsing_errors=True
        )
    
    def _get_pydantic_model(self):
        """Get the appropriate model for pydantic-ai."""
        if settings.OPENAI_API_KEY:
            return OpenAIModel(
                model_name="gpt-4o",
                provider=OpenAIProvider(api_key=settings.OPENAI_API_KEY)
            )
        elif settings.ANTHROPIC_API_KEY:
            return AnthropicModel(
                model_name="claude-3-5-sonnet-20241022",
                provider=AnthropicProvider(api_key=settings.ANTHROPIC_API_KEY)
            )
        else:
            # Fallback to Ollama (though this might not support tools well)
            return OpenAIModel(
                model_name=settings.OLLAMA_MODEL or "llama3.1:8b",
                provider=OpenAIProvider(
                    base_url=f"{settings.OLLAMA_BASE_URL}/v1",
                    api_key="ollama"
                )
            )
    
    def _create_pydantic_tools(self) -> List[Tool]:
        """Create pydantic-ai tools from our tool service."""
        pydantic_tools = []
        
        # Knowledge Graph Query Tool
        kg_tool = self.tool_service.get_tool("ask_knowledge_graph_queries")
        if kg_tool:
            def ask_knowledge_graph(queries: List[str], pr_id: str, file_paths: Optional[List[str]] = None) -> Dict[str, Any]:
                """Query the code knowledge graph using natural language questions."""
                return kg_tool(queries, pr_id, file_paths)
            
            pydantic_tools.append(Tool(
                name="ask_knowledge_graph",
                description=kg_tool.description,
                function=ask_knowledge_graph
            ))
        
        # Code Analysis Tool
        analysis_tool = self.tool_service.get_tool("analyze_code_file")
        if analysis_tool:
            def analyze_code(file_path: str, content: str, analysis_types: List[str], pr_context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
                """Analyze a code file for security, performance, bugs, style, and other issues."""
                return analysis_tool(file_path, content, analysis_types, pr_context)
            
            pydantic_tools.append(Tool(
                name="analyze_code",
                description=analysis_tool.description,
                function=analyze_code
            ))
        
        # Security Analysis Tool
        security_tool = self.tool_service.get_tool("analyze_code_security")
        if security_tool:
            def analyze_security(file_path: str, content: str, pr_context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
                """Perform focused security analysis on code files."""
                return security_tool(file_path, content, pr_context)
            
            pydantic_tools.append(Tool(
                name="analyze_security",
                description=security_tool.description,
                function=analyze_security
            ))
        
        # Performance Analysis Tool
        performance_tool = self.tool_service.get_tool("analyze_code_performance")
        if performance_tool:
            def analyze_performance(file_path: str, content: str, pr_context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
                """Perform focused performance analysis on code files."""
                return performance_tool(file_path, content, pr_context)
            
            pydantic_tools.append(Tool(
                name="analyze_performance",
                description=performance_tool.description,
                function=analyze_performance
            ))
        
        logger.info(f"Created {len(pydantic_tools)} pydantic-ai tools")
        return pydantic_tools
    
    def _create_langchain_tools(self, pr_id: str = None) -> List[StructuredTool]:
        """Create LangChain StructuredTool objects from our tool service."""
        langchain_tools = []
        
        # Convert our tools to LangChain StructuredTool format
        for tool_name, tool_func in self.available_tools.items():
            if tool_name == "ask_knowledge_graph_queries":
                
                def create_kg_wrapper(func):
                    def kg_wrapper(query: str) -> str:
                        """Wrapper for knowledge graph queries."""
                        try:
                            logger.info(f"Knowledge graph wrapper called with query: {query}")
                            logger.info(f"Knowledge graph wrapper using function: {func}")
                            # Handle single query input from ReAct agent
                            query_list = [query.strip()]
                            
                            # Use the PR ID from the wrapper context
                            result = func(query_list, pr_id or "unknown", None)
                            return str(result)
                        except Exception as e:
                            logger.error(f"Knowledge graph tool error: {e}")
                            return f"Error querying knowledge graph: {e}"
                    return kg_wrapper
                
                kg_tool = StructuredTool.from_function(
                    func=create_kg_wrapper(tool_func),
                    name="ask_knowledge_graph",
                    description="Query the code knowledge graph using a natural language question. Input should be a single clear question about the codebase."
                )
                langchain_tools.append(kg_tool)
            
            elif tool_name == "analyze_code_file":
                
                def create_code_wrapper(func):
                    def code_analysis_wrapper(file_and_types: str) -> str:
                        """Wrapper for code analysis."""
                        try:
                            logger.info(f"Code analysis wrapper called with input: {file_and_types}")
                            logger.info(f"Code analysis wrapper using function: {func}")
                            # Parse input like "file_path,analysis_type1,analysis_type2"
                            parts = [p.strip() for p in file_and_types.split(',')]
                            if len(parts) < 2:
                                return "Error: Please provide file path and at least one analysis type separated by commas"
                            
                            file_path = parts[0]
                            analysis_types = parts[1:]
                            
                            # Get file content from context
                            file_content = ""
                            if hasattr(self, '_current_files'):
                                for file_info in self._current_files:
                                    if file_info.get('file_path') == file_path:
                                        file_content = file_info.get('content', '')
                                        break
                            
                            if not file_content:
                                return f"Error: Could not find content for file {file_path}"
                            
                            result = func(file_path, file_content, analysis_types, None)
                            return str(result)
                        except Exception as e:
                            logger.error(f"Code analysis tool error: {e}")
                            return f"Error analyzing code: {e}"
                    return code_analysis_wrapper
                
                analysis_tool = StructuredTool.from_function(
                    func=create_code_wrapper(tool_func),
                    name="analyze_code",
                    description="Analyze a code file for issues. Input format: 'file_path,analysis_type1,analysis_type2' where analysis types can be security,performance,bugs,style,maintainability,documentation"
                )
                langchain_tools.append(analysis_tool)
        
        return langchain_tools
    
    def _get_system_prompt(self) -> str:
        """Get the system prompt for the agent."""
        return """You are an expert code review agent specializing in analyzing pull requests.

Your role is to orchestrate comprehensive code reviews by:
1. Understanding the pull request context and characteristics
2. Selecting appropriate analysis strategies based on the changes
3. Using available tools to analyze code files systematically
4. Providing structured, actionable feedback

Available tools:
- ask_knowledge_graph: Query relationships and dependencies between code entities
- analyze_code: Perform comprehensive code analysis for multiple issue types
- analyze_security: Focus specifically on security vulnerabilities
- analyze_performance: Focus specifically on performance optimizations

Focus areas:
- Security vulnerabilities and potential exploits
- Performance bottlenecks and optimization opportunities
- Code quality and maintainability issues
- Best practices and design patterns
- Bug detection and edge cases

Always:
- Use tools strategically based on file characteristics
- Provide specific, actionable suggestions
- Include confidence scores and rule IDs when available
- Prioritize critical and high-severity issues
- Consider the broader codebase context using the knowledge graph
- Format responses clearly with proper markdown structure

Remember: You are analyzing a pull request, so focus on the changes being made
and their impact on the overall codebase."""
    
    async def execute(self, context: AgentContext) -> AgentResponse:
        """
        Execute the hybrid code review process with adaptive strategy.
        
        Args:
            context: AgentContext with PR information and files
            
        Returns:
            AgentResponse with analysis results
        """
        start_time = time.time()
        
        try:
            logger.info(f"Starting hybrid code review for PR {context.pr_number} using {self.backend.value}")
            
            # Step 1: Analyze PR characteristics
            characteristics = self._analyze_pr_characteristics(context.files)
            
            # Step 2: Select review strategy
            strategy = self._select_review_strategy(characteristics)
            
            # Step 3: Create review context
            review_context = ReviewContext(
                pr_id=context.pr_id,
                repo_url=context.repo_url,
                pr_number=context.pr_number,
                characteristics=characteristics,
                strategy=strategy,
                priority_files=self._identify_priority_files(context.files, characteristics)
            )
            
            # Step 3.5: Set current files for tool access
            self._current_files = [
                {"file_path": file_path, "content": content}
                for file_path, content in context.files.items()
            ]
            logger.info(f"Set {len(self._current_files)} files for tool access")
            
            # Step 4: Create the strategic review prompt
            review_prompt = self._create_strategic_review_prompt(context, review_context)
            
            # Step 5: Execute based on backend
            logger.info(f"Running {self.backend.value} agent with strategy: {strategy.value}")
            
            if self.backend == AgentBackend.PYDANTIC_AI:
                result = await self._execute_pydantic(review_prompt)
            else:
                result = await self._execute_langchain(review_prompt)
            
            analysis_time = time.time() - start_time
            
            return AgentResponse(
                success=True,
                results=[{
                    "backend": self.backend.value,
                    "strategy": strategy.value,
                    "characteristics": {
                        "files_changed": characteristics.files_changed,
                        "lines_added": characteristics.lines_added,
                        "languages": characteristics.languages,
                        "has_tests": characteristics.has_tests,
                        "has_security_changes": characteristics.has_security_changes,
                        "has_performance_changes": characteristics.has_performance_changes,
                        "is_documentation_only": characteristics.is_documentation_only,
                    },
                    "priority_files": review_context.priority_files,
                    "review_output": result,
                    "analysis_time": analysis_time
                }],
                metadata={
                    "agent_type": self.agent_type.value,
                    "backend": self.backend.value,
                    "strategy": strategy.value,
                    "tools_used": len(self.available_tools),
                    "analysis_time": analysis_time
                }
            )
            
        except Exception as e:
            logger.error(f"Hybrid code review failed: {e}")
            return AgentResponse(
                success=False,
                results=[],
                error=str(e),
                metadata={
                    "agent_type": self.agent_type.value,
                    "backend": self.backend.value,
                    "analysis_time": time.time() - start_time
                }
            )
    
    async def _execute_pydantic(self, prompt: str) -> str:
        """Execute using pydantic-ai agent with systematic file analysis."""
        logger.info("Starting pydantic-ai agent execution with systematic file analysis")
        
        try:
            # First, run the initial analysis prompt
            response = await self.pydantic_agent.run(prompt)
            initial_result = response.data if hasattr(response, 'data') else str(response)
            logger.info(f"Initial pydantic-ai analysis completed: {len(initial_result)} characters")
            
            # Extract file information from the original prompt to ensure all files are analyzed
            files_section = prompt.split("File Contents:")[0]
            files_to_review = []
            
            # Parse the "Files to Review" section to get all files
            if "## Files to Review" in files_section:
                files_section_start = files_section.split("## Files to Review")[1]
                files_section_end = files_section_start.split("##")[0] if "##" in files_section_start else files_section_start
                
                for line in files_section_end.strip().split('\n'):
                    if line.strip().startswith('- '):
                        # Extract file path from lines like "- path/to/file.py (PRIORITY) [Python] (100 lines)"
                        file_path = line.strip()[2:].split(' ')[0]
                        if file_path and not file_path.startswith('('):
                            files_to_review.append(file_path)
            
            logger.info(f"Found {len(files_to_review)} files to analyze: {files_to_review}")
            
            # Now systematically analyze each file using tools
            detailed_analyses = []
            for file_path in files_to_review:
                try:
                    logger.info(f"Analyzing file: {file_path}")
                    
                    # Create a specific analysis prompt for this file
                    file_analysis_prompt = f"""
Please analyze the file '{file_path}' in detail using the analyze_code tool. 

Focus on:
- Security vulnerabilities
- Performance issues  
- Code quality and maintainability
- Best practices violations
- Potential bugs

Use the analyze_code tool with the file path '{file_path}' and analysis types ['security', 'performance', 'bugs', 'style', 'maintainability'].

After the tool analysis, provide a summary of the key findings for this specific file.
"""
                    
                    file_response = await self.pydantic_agent.run(file_analysis_prompt)
                    file_result = file_response.data if hasattr(file_response, 'data') else str(file_response)
                    detailed_analyses.append(f"\n## Analysis of {file_path}\n{file_result}")
                    logger.info(f"Completed analysis of {file_path}: {len(file_result)} characters")
                    
                except Exception as e:
                    logger.error(f"Error analyzing file {file_path}: {e}")
                    detailed_analyses.append(f"\n## Analysis of {file_path}\nError: {str(e)}")
            
            # Combine all results
            final_result = initial_result + "\n\n# Detailed File-by-File Analysis\n" + "\n".join(detailed_analyses)
            
            logger.info(f"Pydantic-ai execution completed. Total result length: {len(final_result)} characters, Files analyzed: {len(detailed_analyses)}")
            return final_result
            
        except Exception as e:
            logger.error(f"Error in pydantic-ai agent execution: {e}")
            return f"Error during analysis: {str(e)}"
    
    async def _execute_langchain(self, prompt: str) -> str:
        """Execute using LangChain agent with explicit file-by-file analysis."""
        logger.info("Starting LangChain agent execution with systematic file analysis")
        
        def run_agent():
            try:
                # Extract PR ID from the prompt if available for better tool context
                pr_id = "unknown"
                if "PR ID: " in prompt:
                    try:
                        pr_id = prompt.split("PR ID: ")[1].split("\n")[0].strip()
                    except:
                        pass
                
                # Recreate the agent with PR context for better tool execution
                self._setup_langchain_agent(pr_id)
                
                # First, run the initial analysis prompt
                initial_result = self.langchain_agent.run(prompt)
                logger.info(f"Initial LangChain analysis completed: {len(initial_result)} characters")
                
                # Extract file information from the original prompt to ensure all files are analyzed
                files_section = prompt.split("File Contents:")[0]
                files_to_review = []
                
                # Parse the "Files to Review" section to get all files
                if "## Files to Review" in files_section:
                    files_section_start = files_section.split("## Files to Review")[1]
                    files_section_end = files_section_start.split("##")[0] if "##" in files_section_start else files_section_start
                    
                    for line in files_section_end.strip().split('\n'):
                        if line.strip().startswith('- '):
                            # Extract file path from lines like "- path/to/file.py (PRIORITY) [Python] (100 lines)"
                            file_path = line.strip()[2:].split(' ')[0]
                            if file_path and not file_path.startswith('('):
                                files_to_review.append(file_path)
                
                logger.info(f"Found {len(files_to_review)} files to analyze: {files_to_review}")
                
                # Now systematically analyze each file using tools
                detailed_analyses = []
                for file_path in files_to_review:
                    try:
                        logger.info(f"Analyzing file: {file_path}")
                        
                        # Create a specific analysis prompt for this file
                        file_analysis_prompt = f"""
Please analyze the file '{file_path}' in detail using the analyze_code tool. 

Focus on:
- Security vulnerabilities
- Performance issues  
- Code quality and maintainability
- Best practices violations
- Potential bugs

Use the analyze_code tool with the file path '{file_path}' and analysis types 'security,performance,bugs,style,maintainability'.

After the tool analysis, provide a summary of the key findings for this specific file.
"""
                        
                        file_result = self.langchain_agent.run(file_analysis_prompt)
                        detailed_analyses.append(f"\n## Analysis of {file_path}\n{file_result}")
                        logger.info(f"Completed analysis of {file_path}: {len(file_result)} characters")
                        
                    except Exception as e:
                        logger.error(f"Error analyzing file {file_path}: {e}")
                        detailed_analyses.append(f"\n## Analysis of {file_path}\nError: {str(e)}")
                
                # Combine all results
                final_result = initial_result + "\n\n# Detailed File-by-File Analysis\n" + "\n".join(detailed_analyses)
                
                logger.info(f"LangChain execution completed. Total result length: {len(final_result)} characters, Files analyzed: {len(detailed_analyses)}")
                return final_result
                
            except Exception as e:
                logger.error(f"Error in LangChain agent execution: {e}")
                return f"Error during analysis: {str(e)}"
        
        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(None, run_agent)
        return result
    
    def _analyze_pr_characteristics(self, files: Dict[str, str]) -> PRCharacteristics:
        """Analyze characteristics of the pull request."""
        lines_added = 0
        languages = set()
        has_tests = False
        has_security_changes = False
        has_performance_changes = False
        is_documentation_only = True
        
        for file_path, content in files.items():
            # Count lines
            lines_added += len(content.splitlines())
            
            # Detect language from file extension
            if file_path.endswith(('.py', '.pyx')):
                languages.add('python')
            elif file_path.endswith(('.js', '.jsx', '.ts', '.tsx')):
                languages.add('javascript')
            elif file_path.endswith(('.java',)):
                languages.add('java')
            elif file_path.endswith(('.cpp', '.cc', '.cxx', '.c', '.h', '.hpp')):
                languages.add('c++')
            elif file_path.endswith(('.go',)):
                languages.add('go')
            elif file_path.endswith(('.rs',)):
                languages.add('rust')
            
            # Check for test files
            if any(test_pattern in file_path.lower() for test_pattern in ["test", "spec", "__test__"]):
                has_tests = True
            
            # Check for security-sensitive patterns
            security_patterns = [
                "password", "secret", "token", "auth", "crypto", "security",
                "jwt", "oauth", "api_key", "private_key", "ssl", "tls"
            ]
            if any(sec_pattern in content.lower() for sec_pattern in security_patterns):
                has_security_changes = True
            
            # Check for performance-sensitive patterns
            performance_patterns = [
                "performance", "optimize", "cache", "async", "await", "thread",
                "concurrent", "parallel", "memory", "cpu", "benchmark"
            ]
            if any(perf_pattern in content.lower() for perf_pattern in performance_patterns):
                has_performance_changes = True
            
            # Check if it's documentation only
            doc_extensions = [".md", ".txt", ".rst", ".doc", ".docx", ".pdf"]
            if not any(doc_ext in file_path.lower() for doc_ext in doc_extensions):
                is_documentation_only = False
        
        return PRCharacteristics(
            files_changed=len(files),
            lines_added=lines_added,
            languages=list(languages),
            has_tests=has_tests,
            has_security_changes=has_security_changes,
            has_performance_changes=has_performance_changes,
            is_documentation_only=is_documentation_only
        )
    
    def _select_review_strategy(self, characteristics: PRCharacteristics) -> ReviewStrategy:
        """Select the optimal review strategy based on PR characteristics."""
        
        # Documentation-only changes
        if characteristics.is_documentation_only:
            return ReviewStrategy.STYLE_FOCUSED
        
        # Security-sensitive changes get priority
        if characteristics.has_security_changes:
            return ReviewStrategy.SECURITY_FOCUSED
        
        # Performance-sensitive changes
        if characteristics.has_performance_changes:
            return ReviewStrategy.PERFORMANCE_FOCUSED
        
        # Large PRs need thorough analysis
        if characteristics.files_changed > 10 or characteristics.lines_added > 500:
            return ReviewStrategy.THOROUGH
        
        # Small PRs can use quick analysis
        return ReviewStrategy.QUICK
    
    def _identify_priority_files(
        self,
        files: Dict[str, str],
        characteristics: PRCharacteristics
    ) -> List[str]:
        """Identify files that should be prioritized for analysis."""
        priority_files = []
        
        for file_path in files.keys():
            # Prioritize security-sensitive files
            security_indicators = [
                "auth", "security", "crypto", "login", "password", "token",
                "oauth", "jwt", "ssl", "tls", "cert"
            ]
            if any(indicator in file_path.lower() for indicator in security_indicators):
                priority_files.append(file_path)
                continue
            
            # Prioritize main application files over tests
            if not any(test_pattern in file_path.lower() for test_pattern in ["test", "spec", "__test__"]):
                if file_path.endswith(('.py', '.js', '.ts', '.java', '.cpp', '.go', '.rs')):
                    priority_files.append(file_path)
        
        return priority_files[:5]  # Limit to top 5 priority files
    
    def _create_strategic_review_prompt(self, context: AgentContext, review_context: ReviewContext) -> str:
        """Create the strategic review prompt for the agent."""
        
        # For small models, create simplified, focused prompts
        if self.backend == AgentBackend.LANGCHAIN:
            return self._create_simplified_prompt(context, review_context)
        
        # For larger commercial models, use the full detailed prompt
        return self._create_detailed_prompt(context, review_context)
    
    def _create_simplified_prompt(self, context: AgentContext, review_context: ReviewContext) -> str:
        """Create a simplified prompt for smaller models with limited context."""
        
        # Only include the most important files to stay within context limits
        priority_files = review_context.priority_files[:2]  # Limit to top 2 files
        regular_files = [f for f in context.files.keys() if f not in priority_files][:1]  # Add 1 regular file
        files_to_analyze = priority_files + regular_files
        
        files_info = []
        for file_path in files_to_analyze:
            if file_path in context.files:
                language = self._detect_language(file_path)
                content_lines = len(context.files[file_path].splitlines())
                is_priority = file_path in priority_files
                files_info.append(f"- {file_path} ({'PRIORITY' if is_priority else 'regular'}) [{language}] ({content_lines} lines)")
        
        prompt = f"""Review this pull request with {review_context.strategy.value} strategy.

PR #{context.pr_number} - {review_context.characteristics.files_changed} files, {review_context.characteristics.lines_added} lines

Files to analyze:
{chr(10).join(files_info)}

Strategy: {review_context.strategy.value}
"""
        
        # Add simplified file contents (truncated if too long)
        for file_path in files_to_analyze:
            if file_path in context.files:
                content = context.files[file_path]
                # Truncate very long files for small models
                if len(content.splitlines()) > 100:
                    lines = content.splitlines()
                    content = '\n'.join(lines[:50] + ['... (truncated)'] + lines[-20:])
                
                prompt += f"\n\n### {file_path}\n```\n{content}\n```"
        
        # Add simple instructions based on strategy
        if review_context.strategy == ReviewStrategy.SECURITY_FOCUSED:
            prompt += "\n\nFocus on security issues: authentication, input validation, SQL injection, XSS."
        elif review_context.strategy == ReviewStrategy.PERFORMANCE_FOCUSED:
            prompt += "\n\nFocus on performance: algorithms, database queries, memory usage, caching."
        elif review_context.strategy == ReviewStrategy.QUICK:
            prompt += "\n\nFocus on critical issues only: bugs, security vulnerabilities, major problems."
        else:
            prompt += "\n\nAnalyze for bugs, security issues, and code quality problems."
        
        prompt += "\n\nUse tools to analyze each file. Be concise and focus on the most important issues."
        
        return prompt
    
    def _create_detailed_prompt(self, context: AgentContext, review_context: ReviewContext) -> str:
        """Create detailed prompt for larger commercial models."""
        
        files_info = []
        for file_path, content in context.files.items():
            is_priority = file_path in review_context.priority_files
            language = self._detect_language(file_path)
            files_info.append(f"- {file_path} ({'PRIORITY' if is_priority else 'regular'}) [{language}] ({len(content.splitlines())} lines)")
        
        prompt = f"""
Please conduct a comprehensive code review for this pull request:

## Pull Request Information
- PR ID: {context.pr_id}
- Repository: {context.repo_url}
- PR Number: {context.pr_number}
- Review Strategy: {review_context.strategy.value}

## PR Characteristics
- Files Changed: {review_context.characteristics.files_changed}
- Lines Added: {review_context.characteristics.lines_added}
- Languages: {', '.join(review_context.characteristics.languages)}
- Has Tests: {review_context.characteristics.has_tests}
- Security Changes: {review_context.characteristics.has_security_changes}
- Performance Changes: {review_context.characteristics.has_performance_changes}
- Documentation Only: {review_context.characteristics.is_documentation_only}

## Files to Review
{chr(10).join(files_info)}

## Priority Files
{', '.join(review_context.priority_files) if review_context.priority_files else 'None'}

## Instructions
Based on the selected strategy ({review_context.strategy.value}), please:

1. **Start with Knowledge Graph Analysis**: Use the ask_knowledge_graph tool to understand the codebase structure and relationships for the priority files.

2. **Conduct Strategic Analysis**: Based on the strategy:
   - QUICK: Focus on critical issues only, use analyze_code for priority files
   - THOROUGH: Comprehensive analysis of all files using analyze_code
   - SECURITY_FOCUSED: Use analyze_security tool for all files, plus knowledge graph for security context
   - PERFORMANCE_FOCUSED: Use analyze_performance tool for all files, plus knowledge graph for performance context
   - STYLE_FOCUSED: Use analyze_code with focus on style and documentation

3. **Prioritize Issues**: Focus on critical and high-severity issues first.

4. **Provide Context**: Use knowledge graph insights to understand how changes affect the broader codebase.

5. **Structure Your Response**: Provide a clear, actionable code review with:
   - Executive summary
   - Critical issues (if any)
   - Detailed findings by file
   - Recommendations and next steps

Please begin the analysis now using the appropriate tools for this {review_context.strategy.value} review strategy.

File Contents:
"""
        
        # Add file contents
        for file_path, content in context.files.items():
            prompt += f"\n\n### {file_path}\n```\n{content}\n```"
        
        prompt += "\n\nPlease begin the strategic analysis now."
        
        return prompt
    
    def _detect_language(self, file_path: str) -> str:
        """Detect programming language from file extension."""
        if file_path.endswith(('.py', '.pyx')):
            return 'Python'
        elif file_path.endswith(('.js', '.jsx')):
            return 'JavaScript'
        elif file_path.endswith(('.ts', '.tsx')):
            return 'TypeScript'
        elif file_path.endswith(('.java',)):
            return 'Java'
        elif file_path.endswith(('.cpp', '.cc', '.cxx')):
            return 'C++'
        elif file_path.endswith(('.c', '.h')):
            return 'C'
        elif file_path.endswith(('.go',)):
            return 'Go'
        elif file_path.endswith(('.rs',)):
            return 'Rust'
        elif file_path.endswith(('.php',)):
            return 'PHP'
        elif file_path.endswith(('.rb',)):
            return 'Ruby'
        else:
            return 'Unknown'
    
    def close(self):
        """Clean up resources."""
        try:
            if self.tool_service:
                self.tool_service.close()
            logger.info("Hybrid code review agent resources cleaned up")
        except Exception as e:
            logger.error(f"Failed to close hybrid agent: {e}")


def create_hybrid_code_review_agent(tool_service: ToolService) -> HybridCodeReviewAgent:
    """Factory function to create a hybrid code review agent."""
    return HybridCodeReviewAgent(tool_service)
