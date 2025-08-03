"""Analysis execution utilities for running code analysis workflows."""

import asyncio
from typing import Dict, Any, Optional, List, Tuple, Union
from datetime import datetime
import structlog

from app.core.config import settings
from app.modules.agents.base_agent import AgentContext, AgentResponse, BaseAgent
from app.modules.agents.file_wise_agent import create_file_wise_code_review_agent
from app.services.github_service import GitHubService, FileChange
from app.utils.task_manager import TaskManager

logger = structlog.get_logger(__name__)


class AnalysisExecutor:
    """
    Handles the execution of code analysis workflows.
    
    This class orchestrates the complete analysis pipeline from fetching PR data
    to executing AI-powered code review and returning structured results.
    
    Attributes:
        task_id: Unique identifier for the analysis task
        repo_url: GitHub repository URL
        pr_number: Pull request number to analyze
        github_token: Optional GitHub authentication token
        github_service: GitHub API service instance
    """
    
    def __init__(
        self, 
        task_id: str, 
        repo_url: str, 
        pr_number: int, 
        github_token: Optional[str] = None
    ) -> None:
        """
        Initialize the analysis executor.
        
        Args:
            task_id: Unique identifier for the analysis task
            repo_url: GitHub repository URL
            pr_number: Pull request number to analyze
            github_token: Optional GitHub authentication token for API access
        """
        self.task_id = task_id
        self.repo_url = repo_url
        self.pr_number = pr_number
        self.github_token = github_token
        # Initialize GitHub service with content trimming (500 lines max per file)
        self.github_service = GitHubService(github_token, max_lines_per_file=500)
    
    async def execute_analysis(self, db_session) -> AgentResponse:
        """
        Execute the complete analysis workflow with enhanced configuration support.
        
        Args:
            db_session: Database session for storing results
            
        Returns:
            AgentResponse containing analysis results and metadata
            
        Raises:
            Exception: If analysis workflow fails at any step
        """
        with TaskManager(self.task_id) as task_manager:
            try:
                logger.info("🚀 Starting code review analysis workflow",
                           task_id=self.task_id,
                           repo_url=self.repo_url, 
                           pr_number=self.pr_number,
                           autonomous_enabled=settings.USE_AUTONOMOUS_AGENT)
                
                # Step 1: Fetch PR data (0-20%)
                task_manager.update_status("Fetching PR data from GitHub...")
                pr_data = await self._fetch_pr_data(task_manager)
                
                # Step 2: Initialize analysis components (20-30%)
                task_manager.update_status("Initializing AI analysis agent...")
                agent = await self._initialize_agent(task_manager, db_session)
                
                # Step 3: Prepare analysis context (30-40%)
                task_manager.update_status("Preparing analysis context...")
                context = await self._prepare_context(task_manager, pr_data)
                
                # Step 4: Execute analysis (40-90%)
                task_manager.update_status("Running AI code analysis...")
                task_manager.update_progress(40)
                
                logger.info("🔍 Executing analysis",
                           files_count=len(context.files),
                           agent_type=agent.__class__.__name__)
                
                response = await agent.execute(context)
                task_manager.update_progress(90)
                
                if not response.success:
                    error_msg = response.error or "Analysis execution failed"
                    logger.error("❌ Analysis execution failed", error=error_msg)
                    raise Exception(error_msg)
                
                # Step 5: Finalize and enhance response (90-100%)
                task_manager.update_status("Finalizing analysis results...")
                enhanced_response = self._enhance_response(response, pr_data)
                task_manager.update_progress(100)
                
                logger.info("✅ Analysis workflow completed successfully",
                           execution_time=enhanced_response.metadata.get('execution_time'),
                           files_analyzed=len(context.files),
                           agent_type=enhanced_response.metadata.get('agent_type'))
                
                return enhanced_response
                
            except Exception as e:
                logger.error(f"💥 Analysis execution failed: {e}")
                task_manager.mark_failed(str(e))
                raise
    
    def _enhance_response(self, response: AgentResponse, pr_data: Dict[str, Any]) -> AgentResponse:
        """Enhance the agent response with additional metadata and context."""
        try:
            # Add configuration and execution context
            enhanced_metadata = {
                **response.metadata,
                "execution_context": {
                    "task_id": self.task_id,
                    "repo_url": self.repo_url,
                    "pr_number": self.pr_number,
                    "autonomous_agent_enabled": settings.USE_AUTONOMOUS_AGENT,
                    "total_files_in_pr": pr_data.get("total_files", 0),
                    "github_token_provided": self.github_token is not None,
                    "analysis_timestamp": datetime.utcnow().isoformat()
                },
                "configuration": {
                    "max_file_size": settings.MAX_FILE_SIZE,
                    "max_files_per_pr": settings.MAX_FILES_PER_PR,
                    "task_timeout": settings.TASK_TIMEOUT,
                    "ollama_model": settings.OLLAMA_MODEL,
                    "ai_provider": self._detect_ai_provider()
                }
            }
            
            # Create enhanced response
            return AgentResponse(
                success=response.success,
                result=response.result,
                results=response.results,
                error=response.error,
                metadata=enhanced_metadata
            )
            
        except Exception as e:
            logger.warning(f"Failed to enhance response: {e}")
            return response
    
    def _detect_ai_provider(self) -> str:
        """Detect which AI provider is being used."""
        if settings.OPENAI_API_KEY:
            return "openai"
        elif settings.ANTHROPIC_API_KEY:
            return "anthropic"
        else:
            return "ollama"
    
    async def _fetch_pr_data(self, task_manager: TaskManager) -> Dict[str, Any]:
        """Fetch PR files and metadata from GitHub."""
        try:
            logger.info(f"Fetching PR data for {self.repo_url} #{self.pr_number}")
            task_manager.update_progress(5)
            
            # Fetch PR files and metadata
            pr_files = self.github_service.get_pull_request_files(
                self.repo_url, self.pr_number, self.github_token
            )
            task_manager.update_progress(15)
            
            pr_metadata = self.github_service.get_pull_request_metadata(
                self.repo_url, self.pr_number, self.github_token
            )
            task_manager.update_progress(20)
            
            if not pr_files:
                raise Exception("No files found in the pull request")
            
            logger.info(f"Fetched {len(pr_files)} files from PR")
            
            return {
                "files": pr_files,
                "metadata": pr_metadata,
                "total_files": len(pr_files)
            }
            
        except Exception as e:
            logger.error(f"Failed to fetch PR data: {e}")
            raise Exception(f"GitHub API error: {e}")
    
    async def _initialize_agent(self, task_manager: TaskManager, db_session) -> Any:
        """Initialize the analysis agent and its dependencies."""
        try:
            # Determine which agent to use based on configuration
            use_autonomous = settings.USE_AUTONOMOUS_AGENT

            logger.info("Initializing code review agent",
                       agent_type="autonomous" if use_autonomous else "file_wise",
                       config_value=use_autonomous)
            
            if use_autonomous:
                # Initialize autonomous goal-oriented agent
                try:
                    from app.modules.agents.autonomous_agent import create_autonomous_code_review_agent
                    agent = create_autonomous_code_review_agent(
                        db_session, 
                        max_concurrent_files=1,   # Safe: 1 file concurrently  
                        max_files_to_analyze=15   # Safe: 15 files max per PR
                    )
                    logger.info("✅ Autonomous goal-oriented agent initialized successfully",
                               agent_type="autonomous_goal_oriented",
                               features=["ai_decision_making", "tool_selection", "adaptive_analysis"])
                except ImportError as e:
                    logger.error(f"Failed to import autonomous agent: {e}")
                    logger.info("Falling back to file-wise agent")
                    use_autonomous = False
                except Exception as e:
                    logger.error(f"Failed to create autonomous agent: {e}")
                    logger.info("Falling back to file-wise agent")
                    use_autonomous = False
            
            if not use_autonomous:
                # Initialize file-wise agent (default/fallback)
                from app.modules.agents.file_wise_agent import create_file_wise_code_review_agent
                agent = create_file_wise_code_review_agent(
                    db_session, 
                    max_concurrent_files=1,   # Safe: 1 file concurrently  
                    max_files_to_analyze=15   # Safe: 15 files max per PR
                )
                logger.info("✅ File-wise code review agent initialized successfully",
                           agent_type="file_wise_langchain", 
                           features=["predetermined_analysis", "rule_based", "multi_tool"])
            
            # Add agent metadata to task
            agent_metadata = {
                "agent_type": "autonomous_goal_oriented" if use_autonomous else "file_wise_langchain",
                "configuration": {
                    "max_concurrent_files": 1,
                    "max_files_to_analyze": 15,
                    "autonomous_enabled": use_autonomous
                },
                "capabilities": self._get_agent_capabilities(use_autonomous)
            }
            
            task_manager.update_metadata({"agent_info": agent_metadata})
            task_manager.update_progress(30)
            
            return agent
            
        except Exception as e:
            logger.error(f"Critical failure in agent initialization: {e}")
            raise Exception(f"Agent initialization error: {e}")
    
    def _get_agent_capabilities(self, is_autonomous: bool) -> List[str]:
        """Get list of agent capabilities based on type."""
        if is_autonomous:
            return [
                "goal_oriented_planning",
                "autonomous_decision_making", 
                "intelligent_tool_selection",
                "adaptive_analysis_depth",
                "code_structure_understanding",
                "context_aware_focus"
            ]
        else:
            return [
                "multi_type_analysis",
                "rule_based_selection",
                "predetermined_workflow",
                "comprehensive_coverage",
                "parallel_execution"
            ]
    
    async def _prepare_context(self, task_manager: TaskManager, pr_data: Dict[str, Any]) -> AgentContext:
        """Prepare the analysis context for the agent with enhanced metadata."""
        try:
            logger.info("📋 Preparing analysis context")
            
            pr_files: List[FileChange] = pr_data["files"]
            pr_metadata: Dict[str, Any] = pr_data["metadata"]
            
            # Extract PR info from the nested structure
            pr_info = pr_metadata.get("pr_info", {})
            
            # Convert files to context format with filtering
            files_context = {}
            filtered_files = 0
            
            for file_change in pr_files:
                file_content = None
                
                # Prioritize patch over content for better diff analysis
                if file_change.patch:
                    file_content = file_change.patch
                elif file_change.content:
                    file_content = file_change.content
                else:
                    # For files without patch/content, use placeholder
                    file_content = f"File: {file_change.filename} ({file_change.status})"
                
                # Apply file size filtering
                max_size = settings.MAX_FILE_SIZE
                if len(file_content.encode('utf-8')) <= max_size:
                    files_context[file_change.filename] = file_content
                else:
                    logger.warning(f"Skipping large file: {file_change.filename} ({len(file_content)} chars)")
                    filtered_files += 1
            
            # Apply file count limit
            max_files = settings.MAX_FILES_PER_PR
            if len(files_context) > max_files:
                logger.warning(f"Limiting files from {len(files_context)} to {max_files}")
                files_context = dict(list(files_context.items())[:max_files])
            
            # Detect analysis characteristics
            analysis_characteristics = self._analyze_pr_characteristics(files_context, pr_info)
            
            # Create enhanced agent context
            context = AgentContext(
                pr_id=self.task_id,
                repo_url=self.repo_url,
                pr_number=self.pr_number,
                files=files_context,
                task_manager=task_manager,  # Add task manager for status updates
                additional_context={
                    "pr_metadata": {
                        "title": pr_info.get("title", ""),
                        "description": pr_info.get("description", ""),
                        "author": pr_info.get("author", ""),
                        "base_branch": pr_info.get("base_branch", ""),
                        "head_branch": pr_info.get("head_branch", ""),
                        "files_changed": pr_info.get("files_changed", 0),
                        "additions": pr_info.get("additions", 0),
                        "deletions": pr_info.get("deletions", 0),
                        "state": pr_info.get("state", ""),
                        "created_at": pr_info.get("created_at", ""),
                        "updated_at": pr_info.get("updated_at", "")
                    },
                    "repository": pr_metadata.get("repository", {}),
                    "context": pr_metadata.get("context", {}),
                    "analysis_timestamp": datetime.utcnow().isoformat(),
                    "github_token_available": self.github_token is not None,
                    "analysis_characteristics": analysis_characteristics,
                    "filtering_stats": {
                        "total_files_in_pr": len(pr_files),
                        "files_after_filtering": len(files_context),
                        "files_filtered_by_size": filtered_files,
                        "max_file_size_bytes": max_size,
                        "max_files_per_pr": max_files
                    }
                }
            )
            
            task_manager.update_progress(40)
            logger.info(f"📊 Context prepared",
                       files_included=len(files_context),
                       files_filtered=filtered_files,
                       pr_size=analysis_characteristics.get('size_category'),
                       complexity=analysis_characteristics.get('complexity_category'))
            
            return context
            
        except Exception as e:
            logger.error(f"Failed to prepare context: {e}")
            raise Exception(f"Context preparation error: {e}")
    
    def _analyze_pr_characteristics(self, files: Dict[str, str], pr_info: Dict[str, Any]) -> Dict[str, Any]:
        """Analyze PR characteristics to guide analysis strategy."""
        try:
            # File analysis
            file_count = len(files)
            total_changes = pr_info.get("additions", 0) + pr_info.get("deletions", 0)
            
            # Language detection
            languages = set()
            config_files = 0
            test_files = 0
            
            for filename in files.keys():
                # Language detection
                ext = filename.split('.')[-1].lower() if '.' in filename else ''
                if ext in ['py', 'js', 'ts', 'java', 'go', 'rs', 'cpp', 'c', 'php', 'rb']:
                    languages.add(ext)
                
                # Special file types
                if any(config in filename.lower() for config in ['config', 'settings', '.env', 'docker']):
                    config_files += 1
                
                if any(test in filename.lower() for test in ['test', 'spec', '__test__']):
                    test_files += 1
            
            # Categorization
            size_category = "small" if file_count <= 5 else "medium" if file_count <= 15 else "large"
            complexity_category = "simple" if total_changes <= 100 else "moderate" if total_changes <= 500 else "complex"
            
            return {
                "size_category": size_category,
                "complexity_category": complexity_category,
                "file_count": file_count,
                "total_changes": total_changes,
                "languages": list(languages),
                "config_files": config_files,
                "test_files": test_files,
                "is_multi_language": len(languages) > 1,
                "has_config_changes": config_files > 0,
                "has_tests": test_files > 0
            }
            
        except Exception as e:
            logger.warning(f"Failed to analyze PR characteristics: {e}")
            return {"size_category": "unknown", "complexity_category": "unknown"}


def run_async_analysis(executor: AnalysisExecutor, db_session) -> AgentResponse:
    """Run async analysis in a new event loop."""
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    
    try:
        return loop.run_until_complete(executor.execute_analysis(db_session))
    finally:
        loop.close()
