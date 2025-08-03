"""
File-wise Code Review Agent that processes one file at a time with parallel tool execution.
This approach prevents context limit issues and enables efficient parallel analysis.
"""
import asyncio
import os
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from typing import Dict, List, Any, Optional
import structlog

from langchain_core.tools import Tool
from langchain_community.chat_models import ChatOllama
from langchain_openai import ChatOpenAI
from langchain_anthropic import ChatAnthropic
from langchain.agents import initialize_agent, AgentType as LangChainAgentType

from app.core.config import settings
from app.modules.agents.base_agent import (
    BaseAgent, 
    AgentType, 
    AgentContext, 
    AgentResponse
)
from app.modules.intelligence.inference_service import AnalysisType, InferenceService
from app.modules.intelligence.tools.code_analysis_tools.code_analysis_tool import (
    create_security_analysis_tool,
    create_performance_analysis_tool,
    create_code_analysis_tool
)
from app.modules.parsing.tree_sitter_parser import TreeSitterParser, SupportedLanguage

logger = structlog.get_logger(__name__)


class FileWiseCodeReviewAgent(BaseAgent):
    """
    File-wise code review agent that processes files individually with parallel tool execution.
    
    Key features:
    - Processes one file at a time to avoid context limits
    - Runs all analysis tools in parallel for each file
    - Supports content trimming and smart file prioritization
    - Uses lightweight prompts for each file analysis
    """
    
    def __init__(self, db_session, max_concurrent_files: Optional[int] = 1, max_files_to_analyze: Optional[int] = 15):
        """Initialize the file-wise agent."""
        super().__init__(AgentType.FILE_WISE)
        
        self.db_session = db_session
        self.max_concurrent_files = max_concurrent_files  # Safe: 1 concurrent file
        self.max_files_to_analyze = max_files_to_analyze  # Safe: 15 files max
        
        # Initialize tree-sitter parser for multi-language analysis
        self.tree_parser = TreeSitterParser()
        
        # Initialize SHARED InferenceService - ONE INSTANCE for all analysis
        self.shared_inference_service = InferenceService()
        logger.info("Shared InferenceService initialized for all file analysis")
        
        # Initialize LangChain LLM with quality-first selection
        self.llm = self._initialize_best_llm()
        
        # Create analysis tools
        self.tools = self._create_analysis_tools()
        
        # Initialize LangChain agent with faster settings
        self.agent = initialize_agent(
            tools=self.tools,
            llm=self.llm,
            agent=LangChainAgentType.STRUCTURED_CHAT_ZERO_SHOT_REACT_DESCRIPTION,
            verbose=True,  # Enable verbose for debugging
            max_iterations=3,  # Reduce iterations for speed
            handle_parsing_errors=True
        )
        
        logger.info(f"File-wise code review agent initialized with {len(self.tools)} tools, max {max_files_to_analyze} files, LLM: {self.llm.__class__.__name__}")

    def _initialize_best_llm(self):
        """Initialize the best available LLM for code review quality."""
        
        # Priority order: OpenAI GPT-4 > Anthropic Claude > Ollama
        if settings.OPENAI_API_KEY:
            logger.info("Using OpenAI GPT-4 for superior code analysis quality")
            return ChatOpenAI(
                model="gpt-4o",  # Latest GPT-4 model
                api_key=settings.OPENAI_API_KEY,
                temperature=0.1,  # Low temperature for consistent analysis
                max_tokens=4096,  # Good balance for detailed analysis
                request_timeout=120  # Longer timeout for complex analysis
            )
        
        elif settings.ANTHROPIC_API_KEY:
            logger.info("Using Anthropic Claude for high-quality code analysis")
            return ChatAnthropic(
                model="claude-3-5-sonnet-20241022",  # Latest Claude model
                api_key=settings.ANTHROPIC_API_KEY,
                temperature=0.1,  # Low temperature for consistent analysis
                max_tokens=4096,  # Good balance for detailed analysis
                timeout=120  # Longer timeout for complex analysis
            )
        
        else:
            logger.info("Using Ollama for local code analysis (fallback)")
            return ChatOllama(
                model=settings.OLLAMA_MODEL or "llama3.1:8b",
                base_url=settings.OLLAMA_BASE_URL,
                temperature=0.1,
                num_ctx=4096,  # Smaller context for better local performance
                request_timeout=60  # Shorter timeout for local models
            )
    
    def _create_analysis_tools(self) -> List[Tool]:
        """Create specialized analysis tools."""
        tools = []
        
        # Security Analysis Tool
        tools.append(Tool(
            name="analyze_security",
            description="""Analyze code for security vulnerabilities. Input: file_path,content
            Returns: Security analysis with vulnerabilities found""",
            func=self._analyze_security_wrapper
        ))
        
        # Performance Analysis Tool
        tools.append(Tool(
            name="analyze_performance",
            description="""Analyze code for performance issues. Input: file_path,content
            Returns: Performance analysis with optimization suggestions""",
            func=self._analyze_performance_wrapper
        ))
        
        # Bug Detection Tool
        tools.append(Tool(
            name="analyze_bugs",
            description="""Analyze code for potential bugs. Input: file_path,content
            Returns: Bug analysis with potential issues found""",
            func=self._analyze_bugs_wrapper
        ))
        
        # Code Style Tool
        tools.append(Tool(
            name="analyze_style",
            description="""Analyze code for style and best practice issues. Input: file_path,content
            Returns: Style analysis with improvement suggestions""",
            func=self._analyze_style_wrapper
        ))
        
        return tools
    
    def _analyze_security_wrapper(self, input_str: str) -> str:
        """Wrapper for security analysis."""
        try:
            parts = input_str.split(',', 1)
            if len(parts) != 2:
                return "Error: Input should be 'file_path,content'"
            file_path, content = parts[0].strip(), parts[1].strip()
            return self._analyze_security(file_path, content)
        except Exception as e:
            return f"Error parsing input: {e}"
    
    def _analyze_performance_wrapper(self, input_str: str) -> str:
        """Wrapper for performance analysis."""
        try:
            parts = input_str.split(',', 1)
            if len(parts) != 2:
                return "Error: Input should be 'file_path,content'"
            file_path, content = parts[0].strip(), parts[1].strip()
            return self._analyze_performance(file_path, content)
        except Exception as e:
            return f"Error parsing input: {e}"
    
    def _analyze_bugs_wrapper(self, input_str: str) -> str:
        """Wrapper for bug analysis."""
        try:
            parts = input_str.split(',', 1)
            if len(parts) != 2:
                return "Error: Input should be 'file_path,content'"
            file_path, content = parts[0].strip(), parts[1].strip()
            return self._analyze_bugs(file_path, content)
        except Exception as e:
            return f"Error parsing input: {e}"
    
    def _analyze_style_wrapper(self, input_str: str) -> str:
        """Wrapper for style analysis."""
        try:
            parts = input_str.split(',', 1)
            if len(parts) != 2:
                return "Error: Input should be 'file_path,content'"
            file_path, content = parts[0].strip(), parts[1].strip()
            return self._analyze_style(file_path, content)
        except Exception as e:
            return f"Error parsing input: {e}"
    
    def _analyze_security(self, file_path: str, content: str) -> str:
        """Analyze file for security issues."""
        try:
            tool = create_security_analysis_tool(self.db_session)
            result = tool(file_path=file_path, content=content)
            
            return self._format_analysis_result(result, file_path, "Security")
            
        except Exception as e:
            logger.error(f"Security analysis failed for {file_path}: {e}")
            return f"Security analysis failed: {str(e)}"
    
    def _analyze_performance(self, file_path: str, content: str) -> str:
        """Analyze file for performance issues."""
        try:
            tool = create_performance_analysis_tool(self.db_session)
            result = tool(file_path=file_path, content=content)
            
            return self._format_analysis_result(result, file_path, "Performance")
            
        except Exception as e:
            logger.error(f"Performance analysis failed for {file_path}: {e}")
            return f"Performance analysis failed: {str(e)}"
    
    def _analyze_bugs(self, file_path: str, content: str) -> str:
        """Analyze file for potential bugs."""
        try:
            tool = create_code_analysis_tool(self.db_session)
            result = tool(
                file_path=file_path, 
                content=content, 
                analysis_types=["bugs"]
            )
            
            return self._format_analysis_result(result, file_path, "Bug")
            
        except Exception as e:
            logger.error(f"Bug analysis failed for {file_path}: {e}")
            return f"Bug analysis failed: {str(e)}"
    
    def _analyze_style(self, file_path: str, content: str) -> str:
        """Analyze file for style issues."""
        try:
            tool = create_code_analysis_tool(self.db_session)
            result = tool(
                file_path=file_path, 
                content=content, 
                analysis_types=["style"]
            )
            
            return self._format_analysis_result(result, file_path, "Style")
            
        except Exception as e:
            logger.error(f"Style analysis failed for {file_path}: {e}")
            return f"Style analysis failed: {str(e)}"
    
    def _format_analysis_result(self, result: Any, file_path: str, analysis_type: str) -> str:
        """Format analysis result for agent consumption."""
        if isinstance(result, dict) and "issues" in result:
            issues = result.get("issues", [])
            if not issues:
                return f"No {analysis_type.lower()} issues found in {file_path}"
            
            formatted_issues = []
            for issue in issues:
                formatted_issues.append(
                    f"- Line {issue.get('line_number', 'N/A')}: {issue.get('title', f'{analysis_type} Issue')} "
                    f"(Severity: {issue.get('severity', 'Unknown')})\n"
                    f"  Description: {issue.get('description', 'No description')}\n"
                    f"  Suggestion: {issue.get('suggestion', 'No suggestion')}"
                )
            
            return f"{analysis_type} analysis for {file_path}:\n" + "\n".join(formatted_issues)
        
        return f"{analysis_type} analysis completed for {file_path}: {result}"
    
    async def execute(self, context: AgentContext) -> AgentResponse:
        """
        Execute file-wise code review process.
        Process each file individually with parallel tool execution.
        """
        start_time = time.time()
        
        try:
            logger.info(f"Starting file-wise code review for PR #{context.pr_number}")
            
            # Analyze PR characteristics for smart processing
            characteristics = self._analyze_pr_characteristics(context.files)
            
            # Process files with concurrency control and status updates
            file_results = await self._process_files_concurrently(
                context.files, 
                characteristics, 
                context.pr_number,
                context  # Pass context for task manager access
            )
            
            # Create summary
            summary = self._create_analysis_summary(file_results, characteristics)
            
            execution_time = time.time() - start_time
            
            logger.info(f"File-wise code review completed in {execution_time:.2f}s")
            
            return AgentResponse(
                success=True,
                result=summary,  # Single result string
                results=file_results,  # Multiple results for backwards compatibility
                metadata={
                    "agent_type": "file_wise_langchain",
                    "execution_time": execution_time,
                    "files_analyzed": len(context.files),
                    "analysis_types": ["security", "performance", "bugs", "style"],
                    "characteristics": characteristics.__dict__,
                    "file_results": file_results
                }
            )
            
        except Exception as e:
            logger.error(f"File-wise code review execution failed: {e}")
            return AgentResponse(
                success=False,
                error=str(e),
                result="Analysis failed due to error",  # Add result field
                metadata={
                    "agent_type": "file_wise_langchain",
                    "execution_time": time.time() - start_time
                }
            )

    async def _process_files_concurrently(self, files: Dict[str, str], characteristics, pr_number: int, context: AgentContext) -> List[Dict[str, Any]]:
        """Process files with priority-first processing and safe concurrency."""
        file_results = []
        
        # Prioritize files - PRIORITY FILES FIRST!
        prioritized_files = self._prioritize_files(files, characteristics)
        
        # Apply file limit (default 15 files max)
        if self.max_files_to_analyze is not None:
            limited_files = prioritized_files[:self.max_files_to_analyze]
            logger.info(f"Analyzing {len(limited_files)} files (limited from {len(files)} total)")
        else:
            limited_files = prioritized_files
            logger.info(f"Analyzing ALL {len(limited_files)} files")
        
        # Process files in batches for local Ollama safety
        if self.max_concurrent_files is None:
            # Fallback to safe default if None
            batch_size = 1
            logger.info("Using safe default: 1 concurrent file for local Ollama")
        else:
            batch_size = self.max_concurrent_files
            logger.info(f"Processing {batch_size} files concurrently (safe for local Ollama)")
        
        # Process in batches with priority order preserved
        for i in range(0, len(limited_files), batch_size):
            batch = limited_files[i:i + batch_size]
            batch_info = f"batch {i//batch_size + 1}"
            
            if i == 0:
                batch_info += " (PRIORITY FILES)"
            
            logger.info(f"Processing {batch_info}: {[f.split('/')[-1] for f in batch]}")
            
            # Update status for this batch
            if context.task_manager:
                context.task_manager.update_status(
                    f"Analyzing {batch_info}: {', '.join([f.split('/')[-1] for f in batch])}"
                )
                progress = 40 + (i / len(limited_files)) * 45  # 40% to 85% for file processing
                context.task_manager.update_progress(int(progress))
            
            # Process batch concurrently with SEQUENTIAL analysis per file
            batch_tasks = [
                self._analyze_single_file_safe(file_path, files[file_path], characteristics, pr_number, context)
                for file_path in batch
            ]
            
            batch_results = await asyncio.gather(*batch_tasks, return_exceptions=True)
            
            for file_path, result in zip(batch, batch_results):
                if isinstance(result, Exception):
                    logger.error(f"Error analyzing {file_path}: {result}")
                    file_results.append({
                        "file_path": file_path,
                        "error": str(result),
                        "analysis_time": 0
                    })
                else:
                    file_results.append(result)
            
            # Brief pause between batches for local Ollama stability
            if i + batch_size < len(limited_files):
                await asyncio.sleep(0.5)
        
        return file_results
    
    async def _analyze_single_file(self, file_path: str, content: str, characteristics) -> Dict[str, Any]:
        """Analyze a single file using all relevant tools in parallel."""
        start_time = time.time()
        
        try:
            # Create focused prompt for this file
            prompt = self._create_file_analysis_prompt(file_path, content, characteristics)
            
            # Execute analysis using LangChain agent
            def run_agent():
                try:
                    return self.agent.run(prompt)
                except Exception as e:
                    logger.error(f"Agent execution failed for {file_path}: {e}")
                    return f"Analysis failed: {str(e)}"
            
            # Run in executor to handle sync LangChain agent
            loop = asyncio.get_event_loop()
            result = await loop.run_in_executor(None, run_agent)
            
            analysis_time = time.time() - start_time
            
            return {
                "file_path": file_path,
                "result": result,
                "analysis_time": analysis_time,
                "content_lines": len(content.splitlines()),
                "language": self._detect_language(file_path)
            }
            
        except Exception as e:
            logger.error(f"Error analyzing file {file_path}: {e}")
            return {
                "file_path": file_path,
                "error": str(e),
                "analysis_time": time.time() - start_time
            }

    async def _analyze_single_file_safe(self, file_path: str, content: str, characteristics, pr_number: int, context: AgentContext) -> Dict[str, Any]:
        """Safe analysis for local Ollama - run analysis types SEQUENTIALLY."""
        start_time = time.time()
        
        try:
            # Get file extension for prioritization
            file_ext = os.path.splitext(file_path)[1].lower()
            
            # Quick content check
            if not content.strip() or len(content) < 50:
                summary_text = "File too small or empty for analysis"
                return {
                    "file_path": file_path,
                    "issues": [],
                    "summary": summary_text,
                    "result": summary_text,  # Add for backward compatibility
                    "analysis_time": time.time() - start_time
                }
            
            # Determine which analyses to run based on file type
            analyses_to_run = self._get_relevant_analyses(file_ext, content)
            
            logger.info(f"Running {len(analyses_to_run)} analysis types SEQUENTIALLY for {file_path}")
            
            # Run analyses SEQUENTIALLY for local Ollama safety
            results = {}
            for analysis_type in analyses_to_run:
                try:
                    logger.debug(f"Running {analysis_type} analysis for {file_path}")
                    
                    # Update status for this analysis type
                    if context.task_manager:
                        context.task_manager.update_status(
                            f"Running {analysis_type} analysis on {file_path.split('/')[-1]}"
                        )
                    
                    if analysis_type == "security":
                        result = await self._run_security_analysis(file_path, content, pr_number)
                    elif analysis_type == "performance":
                        result = await self._run_performance_analysis(file_path, content, pr_number)
                    elif analysis_type == "bugs":
                        result = await self._run_bug_analysis(file_path, content, pr_number)
                    elif analysis_type == "style":
                        result = await self._run_style_analysis(file_path, content, pr_number)
                    else:
                        result = []
                    
                    results[analysis_type] = result
                    logger.debug(f"Completed {analysis_type} analysis for {file_path}")
                    
                    # Small delay between analysis types for Ollama stability
                    await asyncio.sleep(0.1)
                    
                except Exception as e:
                    logger.warning(f"Analysis {analysis_type} failed for {file_path}: {e}")
                    results[analysis_type] = []
            
            # Combine results
            all_issues = []
            for analysis_type, issues in results.items():
                for issue in issues:
                    issue["category"] = analysis_type
                    all_issues.append(issue)
            
            summary_text = f"Found {len(all_issues)} issues across {len(results)} analysis types"
            
            return {
                "file_path": file_path,
                "issues": all_issues,
                "summary": summary_text,
                "result": summary_text,  # Add for backward compatibility
                "analysis_time": time.time() - start_time,
                "analyses_run": list(results.keys())
            }
            
        except Exception as e:
            logger.error(f"Error in safe analysis for {file_path}: {e}")
            return {
                "file_path": file_path,
                "error": str(e),
                "analysis_time": time.time() - start_time
            }
        
    async def _analyze_single_file_fast(self, file_path: str, content: str) -> Dict[str, Any]:
        """Fast analysis using direct tool calls instead of agent reasoning."""
        start_time = time.time()
        
        try:
            # Get file extension for prioritization
            file_ext = os.path.splitext(file_path)[1].lower()
            
            # Quick content check
            if not content.strip() or len(content) < 50:
                summary_text = "File too small or empty for analysis"
                return {
                    "file_path": file_path,
                    "issues": [],
                    "summary": summary_text,
                    "result": summary_text,  # Add for backward compatibility
                    "analysis_time": time.time() - start_time
                }
            
            # Determine which analyses to run based on file type
            analyses_to_run = self._get_relevant_analyses(file_ext, content)
            
            # Run analyses in parallel with timeout
            analysis_tasks = []
            for analysis_type in analyses_to_run:
                if analysis_type == "security":
                    task = asyncio.create_task(self._run_security_analysis(file_path, content))
                elif analysis_type == "performance":
                    task = asyncio.create_task(self._run_performance_analysis(file_path, content))
                elif analysis_type == "bugs":
                    task = asyncio.create_task(self._run_bug_analysis(file_path, content))
                elif analysis_type == "style":
                    task = asyncio.create_task(self._run_style_analysis(file_path, content))
                
                analysis_tasks.append((analysis_type, task))
            
            # Wait for all analyses - NO TIMEOUT LIMITS!
            results = {}
            try:
                # Remove timeout - let analyses run as long as needed
                completed_tasks = await asyncio.gather(
                    *[task for _, task in analysis_tasks], 
                    return_exceptions=True
                )
                
                for (analysis_type, _), result in zip(analysis_tasks, completed_tasks):
                    if isinstance(result, Exception):
                        logger.warning(f"Analysis {analysis_type} failed for {file_path}: {result}")
                        results[analysis_type] = []
                    else:
                        results[analysis_type] = result
                        
            except Exception as e:
                logger.error(f"Analysis failed for {file_path}: {e}")
                results = {analysis_type: [] for analysis_type, _ in analysis_tasks}
            
            # Combine results
            all_issues = []
            for analysis_type, issues in results.items():
                for issue in issues:
                    issue["category"] = analysis_type
                    all_issues.append(issue)
            
            summary_text = f"Found {len(all_issues)} issues across {len(results)} analysis types"
            
            return {
                "file_path": file_path,
                "issues": all_issues,
                "summary": summary_text,
                "result": summary_text,  # Add for backward compatibility
                "analysis_time": time.time() - start_time,
                "analyses_run": list(results.keys())
            }
            
        except Exception as e:
            logger.error(f"Error in fast analysis for {file_path}: {e}")
            return {
                "file_path": file_path,
                "error": str(e),
                "analysis_time": time.time() - start_time
            }
    
    def _create_file_analysis_prompt(self, file_path: str, content: str, characteristics) -> str:
        """Create a focused analysis prompt for a single file."""
        language = self._detect_language(file_path)
        content_lines = len(content.splitlines())
        
        # Determine analysis focus based on file characteristics
        focus_areas = self._determine_analysis_focus(file_path, content, characteristics)
        
        prompt = f"""Analyze this {language} file for code quality issues.

File: {file_path} ({content_lines} lines)
Focus Areas: {', '.join(focus_areas)}

Use ALL these tools to analyze the file:
1. analyze_security("{file_path},{{content}}")
2. analyze_performance("{file_path},{{content}}")  
3. analyze_bugs("{file_path},{{content}}")
4. analyze_style("{file_path},{{content}}")

File Content:
```{language.lower()}
{content}
```

Instructions:
- Run each analysis tool with the file path and content
- Focus on {', '.join(focus_areas)} issues for this file type
- Provide a concise summary of findings
- Prioritize critical and high-severity issues
- Be specific about line numbers and actionable fixes

Start analysis now!
"""
        
        return prompt
    
    def _analyze_pr_characteristics(self, files: Dict[str, str]):
        """Analyze PR characteristics for smart processing."""
        
        @dataclass
        class PRCharacteristics:
            files_changed: int
            total_lines: int
            languages: List[str]
            has_tests: bool
            has_security_files: bool
            has_performance_files: bool
            priority_files: List[str]
        
        total_lines = sum(len(content.splitlines()) for content in files.values())
        languages = list(set(self._detect_language(fp) for fp in files.keys()))
        
        has_tests = any("test" in fp.lower() or "spec" in fp.lower() for fp in files.keys())
        
        security_patterns = ["auth", "security", "crypto", "login", "token", "jwt", "oauth"]
        has_security_files = any(
            any(pattern in fp.lower() for pattern in security_patterns)
            for fp in files.keys()
        )
        
        performance_patterns = ["cache", "async", "performance", "optimize", "concurrent"]
        has_performance_files = any(
            any(pattern in content.lower() for pattern in performance_patterns)
            for content in files.values()
        )
        
        # Identify priority files using tree-sitter analysis
        priority_files = self._analyze_files_with_tree_sitter(files)
        
        return PRCharacteristics(
            files_changed=len(files),
            total_lines=total_lines,
            languages=languages,
            has_tests=has_tests,
            has_security_files=has_security_files,
            has_performance_files=has_performance_files,
            priority_files=priority_files
        )
    
    def _prioritize_files(self, files: Dict[str, str], characteristics) -> List[str]:
        """Prioritize files for analysis - PRIORITY FILES FIRST!"""
        # Get priority files from characteristics
        priority_files = characteristics.priority_files.copy()
        
        # Get remaining files (non-priority)
        remaining_files = [
            fp for fp in files.keys() 
            if fp not in priority_files
        ]
        
        # Sort remaining files by relevance
        remaining_files.sort(key=lambda f: (
            # Test files last
            1 if any(test in f.lower() for test in ["test", "spec", "__test__"]) else 0,
            # Config files after code files  
            1 if f.lower().endswith(('.json', '.yaml', '.yml', '.md', '.txt')) else 0,
            # Alphabetical
            f
        ))
        
        # FORCE PRIORITY FILES FIRST, then remaining
        final_order = priority_files + remaining_files
        
        logger.info(f"File processing order: {len(priority_files)} priority files first, then {len(remaining_files)} remaining")
        
        return final_order
    
    def _analyze_files_with_tree_sitter(self, files: Dict[str, str]) -> List[str]:
        """Use tree-sitter to analyze file content and prioritize based on code structure."""
        file_scores = []
        
        logger.info("Analyzing files with tree-sitter for smart prioritization")
        
        for file_path, content in files.items():
            try:
                # Skip non-code files
                if self._should_skip_file(file_path):
                    continue
                
                # Parse file with tree-sitter
                parsed_file = self.tree_parser.parse_file(file_path, content)
                
                # Calculate priority score based on code analysis
                score = self._calculate_file_priority_score(file_path, parsed_file, content)
                
                file_scores.append((file_path, score))
                
                logger.debug(f"File {file_path}: score={score:.2f}, entities={len(parsed_file.entities)}")
                
            except Exception as e:
                logger.warning(f"Failed to analyze {file_path} with tree-sitter: {e}")
                # Fallback to basic scoring
                score = self._calculate_basic_priority_score(file_path, content)
                file_scores.append((file_path, score))
        
        # Sort by priority score (highest first)
        file_scores.sort(key=lambda x: x[1], reverse=True)
        
        priority_files = [file_path for file_path, score in file_scores]
        
        logger.info(f"Tree-sitter analysis completed: {len(priority_files)} files prioritized")
        return priority_files
    
    def _should_skip_file(self, file_path: str) -> bool:
        """Determine if file should be skipped from priority analysis."""
        skip_extensions = {'.md', '.txt', '.json', '.yaml', '.yml', '.xml', '.ini', '.cfg', '.conf', '.lock', '.log'}
        skip_patterns = {'__pycache__', '.git', 'node_modules', '.pytest_cache', '.mypy_cache', 'dist', 'build'}
        
        # Skip by extension
        if any(file_path.lower().endswith(ext) for ext in skip_extensions):
            return True
        
        # Skip by directory patterns
        if any(pattern in file_path.lower() for pattern in skip_patterns):
            return True
        
        return False
    
    def _calculate_file_priority_score(self, file_path: str, parsed_file, content: str) -> float:
        """Calculate priority score based on tree-sitter analysis."""
        score = 0.0
        
        # Language importance (some languages are more critical)
        language_weights = {
            SupportedLanguage.PYTHON: 1.0,
            SupportedLanguage.JAVASCRIPT: 0.9,
            SupportedLanguage.TYPESCRIPT: 0.9,
            SupportedLanguage.JAVA: 0.8,
            SupportedLanguage.GO: 0.8,
            SupportedLanguage.RUST: 0.7,
            SupportedLanguage.CPP: 0.7,
            SupportedLanguage.C: 0.6,
        }
        
        if parsed_file.language and parsed_file.language in language_weights:
            score += language_weights[parsed_file.language] * 10
        
        # Code complexity (more entities = more important)
        entities_count = len(parsed_file.entities)
        if entities_count > 0:
            score += min(entities_count * 2, 20)  # Cap at 20 points
        
        # Function/class analysis
        functions = [e for e in parsed_file.entities if e.type in ['function', 'method']]
        classes = [e for e in parsed_file.entities if e.type in ['class', 'struct', 'interface']]
        
        score += len(functions) * 1.5  # Functions are important
        score += len(classes) * 3      # Classes are very important
        
        # Import analysis (many imports = central file)
        imports = [e for e in parsed_file.entities if e.type == 'import']
        score += len(imports) * 0.5
        
        # File path analysis (shorter paths = more central)
        path_depth = file_path.count('/')
        score += max(10 - path_depth, 0)  # Prefer files closer to root
        
        # Core file patterns (multi-language)
        core_patterns = {
            'main', 'app', 'server', 'api', 'service', 'controller', 'model', 'view',
            'handler', 'router', 'middleware', 'config', 'settings', 'core', 'base',
            'index', 'init', 'setup', 'bootstrap'
        }
        
        filename = os.path.basename(file_path).lower()
        for pattern in core_patterns:
            if pattern in filename:
                score += 15  # High boost for core files
                break
        
        # Entry point detection (multi-language)
        entry_point_patterns = {
            'main.py', 'app.py', '__main__.py', 'index.js', 'server.js', 'app.js',
            'main.ts', 'index.ts', 'Main.java', 'Application.java', 'main.go',
            'main.rs', 'lib.rs', 'main.cpp', 'main.c'
        }
        
        if filename in entry_point_patterns:
            score += 25  # Very high boost for entry points
        
        # Security-sensitive patterns
        security_patterns = {'auth', 'security', 'crypto', 'login', 'token', 'jwt', 'oauth', 'permission'}
        if any(pattern in filename for pattern in security_patterns):
            score += 12
        
        # Performance-critical patterns  
        perf_patterns = {'cache', 'async', 'performance', 'optimize', 'concurrent', 'parallel'}
        if any(pattern in filename or pattern in content.lower() for pattern in perf_patterns):
            score += 8
        
        # Test files get lower priority
        test_patterns = {'test', 'spec', '__test__', '.test.', '.spec.'}
        if any(pattern in filename for pattern in test_patterns):
            score *= 0.3  # Reduce score for test files
        
        return score
    
    def _calculate_basic_priority_score(self, file_path: str, content: str) -> float:
        """Fallback scoring when tree-sitter fails."""
        score = 0.0
        filename = os.path.basename(file_path).lower()
        
        # Basic language detection
        if file_path.endswith(('.py', '.js', '.ts', '.java', '.go')):
            score += 10
        
        # Core patterns
        core_patterns = ['main', 'app', 'server', 'api', 'service']
        score += sum(5 for pattern in core_patterns if pattern in filename)
        
        # Content length (more content = more important)
        score += min(len(content.splitlines()) * 0.1, 10)
        
        # Path depth
        score += max(8 - file_path.count('/'), 0)
        
        return score
    
    def _determine_analysis_focus(self, file_path: str, content: str, characteristics) -> List[str]:
        """Determine analysis focus areas for a specific file."""
        focus_areas = ["security", "performance", "bugs", "style"]  # Default all
        
        # Security-sensitive files get extra security focus
        if any(pattern in file_path.lower() for pattern in ["auth", "security", "crypto", "login"]):
            focus_areas = ["security", "bugs", "style", "performance"]
        
        # Performance-critical files
        if any(pattern in content.lower() for pattern in ["async", "cache", "performance", "optimize"]):
            focus_areas = ["performance", "bugs", "security", "style"]
        
        # Test files get different focus
        if any(pattern in file_path.lower() for pattern in ["test", "spec", "__test__"]):
            focus_areas = ["bugs", "style", "performance", "security"]
        
        return focus_areas
    
    def _detect_language(self, file_path: str) -> str:
        """Detect programming language using tree-sitter."""
        # Use tree-sitter for accurate language detection
        tree_sitter_lang = self.tree_parser.detect_language(file_path)
        
        if tree_sitter_lang:
            # Map tree-sitter language to readable string
            language_mapping = {
                SupportedLanguage.PYTHON: 'Python',
                SupportedLanguage.JAVASCRIPT: 'JavaScript', 
                SupportedLanguage.TYPESCRIPT: 'TypeScript',
                SupportedLanguage.JAVA: 'Java',
                SupportedLanguage.GO: 'Go',
                SupportedLanguage.RUST: 'Rust',
                SupportedLanguage.CPP: 'C++',
                SupportedLanguage.C: 'C',
            }
            return language_mapping.get(tree_sitter_lang, 'Unknown')
        
        # Fallback to extension-based detection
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
        elif file_path.endswith(('.rb',)):
            return 'Ruby'
        elif file_path.endswith(('.php',)):
            return 'PHP'
        else:
            return 'Unknown'
    
    def _get_relevant_analyses(self, file_ext: str, content: str) -> List[str]:
        """Determine which analyses are relevant for this file type using smart detection."""
        analyses = []
        
        # Detect language using tree-sitter for more accurate analysis selection
        lang = None
        try:
            # Try to detect from extension first for performance
            for ext_lang, tree_lang in [
                (['.py', '.pyx'], SupportedLanguage.PYTHON),
                (['.js', '.jsx'], SupportedLanguage.JAVASCRIPT),
                (['.ts', '.tsx'], SupportedLanguage.TYPESCRIPT),
                (['.java'], SupportedLanguage.JAVA),
                (['.go'], SupportedLanguage.GO),
                (['.rs'], SupportedLanguage.RUST),
                (['.cpp', '.cc', '.cxx', '.hpp'], SupportedLanguage.CPP),
                (['.c', '.h'], SupportedLanguage.C),
            ]:
                if file_ext in ext_lang:
                    lang = tree_lang
                    break
        except Exception:
            pass
        
        # Language-specific analysis selection
        if lang in [SupportedLanguage.PYTHON, SupportedLanguage.JAVASCRIPT, SupportedLanguage.TYPESCRIPT]:
            # High-level languages: all analyses
            analyses = ["security", "performance", "bugs", "style"]
            
        elif lang in [SupportedLanguage.JAVA, SupportedLanguage.GO]:
            # Enterprise/systems languages: focus on architecture
            analyses = ["bugs", "performance", "security", "style"]
            
        elif lang in [SupportedLanguage.RUST, SupportedLanguage.CPP, SupportedLanguage.C]:
            # Systems languages: focus on memory safety and performance
            analyses = ["bugs", "performance", "security", "style"]
            
        else:
            # Unknown or unsupported languages: basic analysis
            if file_ext in ['.json', '.yaml', '.yml', '.xml', '.ini', '.cfg', '.conf']:
                # Config files: only style
                analyses = ["style"]
            elif file_ext in ['.md', '.txt', '.rst']:
                # Documentation: skip analysis
                analyses = []
            else:
                # Other code files: basic analysis
                analyses = ["bugs", "style"]
        
        # Content-based enhancement
        content_lower = content.lower()
        
        # Security-sensitive content
        security_keywords = ['password', 'token', 'key', 'secret', 'auth', 'crypto', 'jwt', 'oauth', 'login']
        if any(keyword in content_lower for keyword in security_keywords) and "security" not in analyses:
            analyses.insert(0, "security")  # Prioritize security
        
        # Performance-sensitive content
        perf_keywords = ['async', 'await', 'promise', 'concurrent', 'parallel', 'cache', 'optimize', 'performance']
        if any(keyword in content_lower for keyword in perf_keywords) and "performance" not in analyses:
            analyses.append("performance")
        
        # Database/API content
        db_keywords = ['database', 'query', 'sql', 'mongodb', 'redis', 'api', 'endpoint', 'request', 'response']
        if any(keyword in content_lower for keyword in db_keywords):
            if "security" not in analyses:
                analyses.insert(0, "security")
            if "performance" not in analyses:
                analyses.append("performance")
        
        return analyses

    async def _run_security_analysis(self, file_path: str, content: str, pr_number: int) -> List[Dict[str, Any]]:
        """Run security analysis using shared inference service."""
        try:
            # Use shared inference service directly - NO new InferenceService creation
            # Parse file for inference service
            parsed_file = self.tree_parser.parse_file(file_path, content)
            
            # Run analysis
            result = await self.shared_inference_service.analyze_file(
                parsed_file=parsed_file,
                analysis_types=[AnalysisType.SECURITY],
                pr_context={
                    "file_path": file_path,
                    "content": content,
                    "pr_id": pr_number,
                }
            )
            
            # Extract security issues from result
            security_issues = []
            if result and hasattr(result, 'analyses'):
                for analysis in result.analyses:
                    if analysis.analysis_type.value == "security":
                        for issue in analysis.issues:
                            security_issues.append({
                                "type": "security",
                                "line": getattr(issue, 'line_number', None),
                                "description": issue.description,
                                "severity": getattr(issue, 'severity', 'medium'),
                                "suggestion": getattr(issue, 'suggestion', '')
                            })
            
            return security_issues
            
        except Exception as e:
            logger.warning(f"Security analysis failed for {file_path}: {e}")
            return []

    async def _run_performance_analysis(self, file_path: str, content: str, pr_number: int) -> List[Dict[str, Any]]:
        """Run performance analysis using shared inference service."""
        try:
            # Use shared inference service directly - NO new InferenceService creation
            # Parse file for inference service
            parsed_file = self.tree_parser.parse_file(file_path, content)
            
            # Run analysis
            result = await self.shared_inference_service.analyze_file(
                parsed_file=parsed_file,
                analysis_types=[AnalysisType.PERFORMANCE],
                pr_context={
                    "file_path": file_path,
                    "content": content,
                    "pr_id": pr_number,
                }
            )
            
            # Extract performance issues from result
            performance_issues = []
            if result and hasattr(result, 'analyses'):
                for analysis in result.analyses:
                    if analysis.analysis_type.value == "performance":
                        for issue in analysis.issues:
                            performance_issues.append({
                                "type": "performance",
                                "line": getattr(issue, 'line_number', None),
                                "description": issue.description,
                                "severity": getattr(issue, 'severity', 'medium'),
                                "suggestion": getattr(issue, 'suggestion', '')
                            })
            
            return performance_issues
            
        except Exception as e:
            logger.warning(f"Performance analysis failed for {file_path}: {e}")
            return []

    async def _run_bug_analysis(self, file_path: str, content: str, pr_number: int) -> List[Dict[str, Any]]:
        """Run bug analysis using shared inference service."""
        try:
            # Use shared inference service directly - NO new InferenceService creation
            # Parse file for inference service
            parsed_file = self.tree_parser.parse_file(file_path, content)
            
            # Run analysis
            result = await self.shared_inference_service.analyze_file(
                parsed_file=parsed_file,
                analysis_types=[AnalysisType.BUGS],
                pr_context={
                    "file_path": file_path,
                    "content": content,
                    "pr_id": pr_number,
                }
            )
            
            # Extract bug issues from result
            bug_issues = []
            if result and hasattr(result, 'analyses'):
                for analysis in result.analyses:
                    if analysis.analysis_type.value == "bugs":
                        for issue in analysis.issues:
                            bug_issues.append({
                                "type": "bug",
                                "line": getattr(issue, 'line_number', None),
                                "description": issue.description,
                                "severity": getattr(issue, 'severity', 'medium'),
                                "suggestion": getattr(issue, 'suggestion', '')
                            })
            
            return bug_issues
            
        except Exception as e:
            logger.warning(f"Bug analysis failed for {file_path}: {e}")
            return []

    async def _run_style_analysis(self, file_path: str, content: str, pr_number: int) -> List[Dict[str, Any]]:
        """Run style analysis using shared inference service."""
        try:
            # Use shared inference service directly - NO new InferenceService creation
            # Parse file for inference service
            parsed_file = self.tree_parser.parse_file(file_path, content)
            
            # Import AnalysisType from inference service
            
            # Run analysis
            result = await self.shared_inference_service.analyze_file(
                parsed_file=parsed_file,
                analysis_types=[AnalysisType.STYLE],
                pr_context={
                    "file_path": file_path,
                    "content": content,
                    "pr_id": pr_number,
                }
            )
            
            # Extract style issues from result
            style_issues = []
            if result and hasattr(result, 'analyses'):
                for analysis in result.analyses:
                    if analysis.analysis_type.value == "style":
                        for issue in analysis.issues:
                            style_issues.append({
                                "type": "style",
                                "line": getattr(issue, 'line_number', None),
                                "description": issue.description,
                                "severity": getattr(issue, 'severity', 'low'),
                                "suggestion": getattr(issue, 'suggestion', '')
                            })
            
            return style_issues
            
        except Exception as e:
            logger.warning(f"Style analysis failed for {file_path}: {e}")
            return []
    
    def _create_analysis_summary(self, file_results: List[Dict[str, Any]], characteristics) -> str:
        """Create a comprehensive analysis summary."""
        total_files = len(file_results)
        successful_analyses = [r for r in file_results if "error" not in r]
        failed_analyses = [r for r in file_results if "error" in r]
        
        total_time = sum(r.get("analysis_time", 0) for r in file_results)
        
        summary = f"""# File-wise Code Review Summary

## Overview
- **Files Analyzed**: {total_files}
- **Successful**: {len(successful_analyses)}
- **Failed**: {len(failed_analyses)}
- **Total Analysis Time**: {total_time:.2f}s
- **Languages**: {', '.join(characteristics.languages)}

## PR Characteristics
- **Files Changed**: {characteristics.files_changed}
- **Total Lines**: {characteristics.total_lines}
- **Has Tests**: {characteristics.has_tests}
- **Security-Sensitive**: {characteristics.has_security_files}
- **Performance-Critical**: {characteristics.has_performance_files}

## File Analysis Results

"""
        
        # Add individual file results
        for result in successful_analyses:
            file_path = result["file_path"]
            analysis_time = result["analysis_time"]
            language = result.get("language", "Unknown")
            
            summary += f"### {file_path} [{language}] ({analysis_time:.2f}s)\n"
            # Use 'summary' field instead of 'result' for new format
            result_text = result.get('summary', result.get('result', 'No analysis result'))
            summary += f"{result_text}\n\n"
        
        # Add failed analyses
        if failed_analyses:
            summary += "## Failed Analyses\n"
            for result in failed_analyses:
                summary += f"- **{result['file_path']}**: {result['error']}\n"
        
        # Add recommendations
        summary += """
## Recommendations
1. Review all critical and high-severity issues first
2. Focus on security vulnerabilities in priority files
3. Address performance issues in hot paths
4. Consider code style improvements for maintainability

## Next Steps
- Fix critical security issues immediately
- Plan performance optimizations for next sprint
- Address code quality issues in development workflow
"""
        
        return summary
    
    def close(self):
        """Clean up resources."""
        logger.info("Closing file-wise code review agent")


def create_file_wise_code_review_agent(
    db_session, 
    max_concurrent_files: Optional[int] = 1,   # Safe for local Ollama
    max_files_to_analyze: Optional[int] = 15   # Reasonable file limit
) -> FileWiseCodeReviewAgent:
    """Factory function to create a file-wise code review agent with safe defaults."""
    return FileWiseCodeReviewAgent(db_session, max_concurrent_files, max_files_to_analyze)
