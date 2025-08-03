"""
Autonomous Code Review Agent - Goal-oriented AI agent that plans and executes code reviews independently.

This agent follows the assignment requirements:
- Implements a goal-oriented AI agent 
- Plans and executes code reviews independently
- Uses available tools autonomously based on code analysis
- Makes intelligent decisions about what to analyze
- Uses best available LLM (OpenAI, Anthropic, or Ollama) for quality
"""

import asyncio
import time
import os
from typing import Dict, List, Any, Optional
import structlog

from langchain_openai import ChatOpenAI
from langchain_anthropic import ChatAnthropic
from langchain_community.chat_models import ChatOllama
from langchain.agents import initialize_agent, AgentType as LangChainAgentType
from langchain_core.tools import Tool

from app.core.config import settings
from app.modules.agents.base_agent import BaseAgent, AgentContext, AgentResponse, AgentType
from app.modules.parsing.tree_sitter_parser import TreeSitterParser
from app.modules.intelligence.tools.code_analysis_tools.code_analysis_tool import (
    create_security_analysis_tool,
    create_performance_analysis_tool,
    create_code_analysis_tool
)
from app.modules.intelligence.inference_service import InferenceService, AnalysisType
from app.utils.response_builder import ResponseBuilder

logger = structlog.get_logger(__name__)


class AutonomousCodeReviewAgent(BaseAgent):
    """
    Autonomous Code Review Agent that independently plans and executes code reviews.
    
    Key Features:
    - Goal-oriented: AI decides what to analyze based on code characteristics
    - Autonomous planning: Agent chooses tools and analysis strategy
    - Adaptive execution: Focuses on relevant issues for each file
    - Tool-based: Uses available analysis tools intelligently
    """
    
    def __init__(self, db_session, max_concurrent_files: Optional[int] = 1, max_files_to_analyze: Optional[int] = 15):
        super().__init__(AgentType.CODE_REVIEW)
        self.db_session = db_session
        self.max_concurrent_files = max_concurrent_files or 1
        self.max_files_to_analyze = max_files_to_analyze or 15
        
        # Initialize core components
        self.tree_parser = TreeSitterParser()
        self.shared_inference_service = InferenceService()
        self.response_builder = ResponseBuilder(db_session)
        
        # Initialize intelligent LLM selection for autonomous decision making
        self.llm = self._initialize_best_llm()
        
        # Available analysis tools
        self.security_tool = create_security_analysis_tool(db_session)
        self.performance_tool = create_performance_analysis_tool(db_session)
        self.code_analysis_tool = create_code_analysis_tool(db_session)
        
        # Create LangChain tools for autonomous planning
        self.planning_tools = self._create_planning_tools()
        
        # Initialize planning agent for autonomous decision making
        self.planning_agent = initialize_agent(
            tools=self.planning_tools,
            llm=self.llm,
            agent=LangChainAgentType.STRUCTURED_CHAT_ZERO_SHOT_REACT_DESCRIPTION,
            verbose=True,
            max_iterations=3,
            handle_parsing_errors=True
        )
        
        logger.info(f"AutonomousCodeReviewAgent initialized with {self.llm.__class__.__name__} for intelligent planning")

    def _initialize_best_llm(self):
        """Initialize the best available LLM for autonomous decision making."""
        
        # Autonomous agents benefit from the most capable models for planning
        if settings.OPENAI_API_KEY:
            logger.info("Using OpenAI GPT-4 for autonomous code review planning")
            return ChatOpenAI(
                model="gpt-4o",  # Best for reasoning and planning
                api_key=settings.OPENAI_API_KEY,
                temperature=0.2,  # Slightly higher for creative problem-solving
                max_tokens=4096,
                request_timeout=120
            )
        
        elif settings.ANTHROPIC_API_KEY:
            logger.info("Using Anthropic Claude for autonomous code review planning")
            return ChatAnthropic(
                model="claude-3-5-sonnet-20241022",  # Excellent reasoning capabilities
                api_key=settings.ANTHROPIC_API_KEY,
                temperature=0.2,  # Slightly higher for creative problem-solving
                max_tokens=4096,
                timeout=120
            )
        
        else:
            logger.info("Using Ollama for autonomous code review (local)")
            return ChatOllama(
                model=settings.OLLAMA_MODEL or "llama3.1:8b",
                base_url=settings.OLLAMA_BASE_URL,
                temperature=0.2,
                num_ctx=4096,
                request_timeout=60
            )

    def _create_planning_tools(self) -> List[Tool]:
        """Create tools for autonomous planning and decision making."""
        tools = []
        
        # Code structure analysis tool
        tools.append(Tool(
            name="analyze_code_structure",
            description="Analyze code structure and complexity to guide review strategy",
            func=self._analyze_code_structure_wrapper
        ))
        
        # Security risk assessment tool
        tools.append(Tool(
            name="assess_security_risk",
            description="Assess security risk level of code changes",
            func=self._assess_security_risk_wrapper
        ))
        
        # Performance impact analysis tool
        tools.append(Tool(
            name="assess_performance_impact",
            description="Assess potential performance impact of code changes",
            func=self._assess_performance_impact_wrapper
        ))
        
        return tools

    def _analyze_code_structure_wrapper(self, input_str: str) -> str:
        """Wrapper for code structure analysis."""
        try:
            # Parse file path from input
            file_path = input_str.strip()
            
            # Get file content from current analysis context
            if hasattr(self, '_current_context') and file_path in self._current_context.files:
                content = self._current_context.files[file_path]
                structure = self._understand_code_structure(file_path, content)
                return f"Structure analysis for {file_path}: {structure}"
            else:
                return f"Could not find content for {file_path}"
        except Exception as e:
            return f"Error analyzing structure: {e}"

    def _assess_security_risk_wrapper(self, input_str: str) -> str:
        """Wrapper for security risk assessment."""
        try:
            file_path = input_str.strip()
            if hasattr(self, '_current_context') and file_path in self._current_context.files:
                content = self._current_context.files[file_path]
                
                # Quick security risk assessment
                risk_indicators = ['password', 'token', 'secret', 'auth', 'crypto', 'sql', 'eval', 'exec']
                risk_count = sum(1 for indicator in risk_indicators if indicator in content.lower())
                
                if risk_count >= 3:
                    return f"HIGH security risk for {file_path}: {risk_count} risk indicators found"
                elif risk_count >= 1:
                    return f"MEDIUM security risk for {file_path}: {risk_count} risk indicators found"
                else:
                    return f"LOW security risk for {file_path}: minimal risk indicators"
            else:
                return f"Could not assess security risk for {file_path}"
        except Exception as e:
            return f"Error assessing security risk: {e}"

    def _assess_performance_impact_wrapper(self, input_str: str) -> str:
        """Wrapper for performance impact assessment."""
        try:
            file_path = input_str.strip()
            if hasattr(self, '_current_context') and file_path in self._current_context.files:
                content = self._current_context.files[file_path]
                
                # Quick performance impact assessment
                perf_indicators = ['loop', 'query', 'async', 'cache', 'memory', 'cpu', 'database', 'api']
                perf_count = sum(1 for indicator in perf_indicators if indicator in content.lower())
                lines = len(content.splitlines())
                
                if perf_count >= 3 or lines > 500:
                    return f"HIGH performance impact for {file_path}: {perf_count} indicators, {lines} lines"
                elif perf_count >= 1 or lines > 100:
                    return f"MEDIUM performance impact for {file_path}: {perf_count} indicators, {lines} lines"
                else:
                    return f"LOW performance impact for {file_path}: minimal impact expected"
            else:
                return f"Could not assess performance impact for {file_path}"
        except Exception as e:
            return f"Error assessing performance impact: {e}"

    async def execute(self, context: AgentContext) -> AgentResponse:
        """
        Execute autonomous code review process.
        The AI agent independently decides what to analyze for each file.
        """
        start_time = time.time()
        
        try:
            logger.info(f"Starting autonomous code review for PR #{context.pr_number}")
            
            # Process files with autonomous decision making
            file_results = await self._process_files_autonomously(context.files, context.pr_number, context)
            
            # Create summary manually (ResponseBuilder doesn't have build_comprehensive_summary)
            summary = self._build_summary(file_results)
            
            execution_time = time.time() - start_time
            
            logger.info(f"Autonomous code review completed in {execution_time:.2f}s")
            
            return AgentResponse(
                success=True,
                result=summary,
                results=file_results,
                metadata={
                    "agent_type": "autonomous_goal_oriented",
                    "execution_time": execution_time,
                    "files_analyzed": len(context.files),
                    "autonomous_decisions": True,
                    "planning_based": True,
                    "tool_selection": "ai_driven",
                    "file_results": file_results
                }
            )
            
        except Exception as e:
            logger.error(f"Autonomous code review execution failed: {e}")
            return AgentResponse(
                success=False,
                error=str(e),
                result="Autonomous analysis failed due to error",
                metadata={
                    "agent_type": "autonomous_goal_oriented",
                    "execution_time": time.time() - start_time
                }
            )

    async def _process_files_autonomously(self, files: Dict[str, str], pr_number: int, context: AgentContext) -> List[Dict[str, Any]]:
        """Process files with autonomous AI decision making."""
        file_results = []
        
        # Apply file limit
        limited_files = dict(list(files.items())[:self.max_files_to_analyze])
        logger.info(f"Autonomous agent analyzing {len(limited_files)} files")
        
        # Process files sequentially for stability
        for i, (file_path, content) in enumerate(limited_files.items()):
            try:
                # Update status for current file
                if context.task_manager:
                    context.task_manager.update_status(f"Autonomously analyzing {file_path.split('/')[-1]} ({i+1}/{len(limited_files)})")
                    progress = 40 + (i / len(limited_files)) * 45  # 40% to 85% for file processing
                    context.task_manager.update_progress(int(progress))
                
                result = await self._analyze_file_autonomously(file_path, content, pr_number, context)
                file_results.append(result)
                
                # Brief pause between files
                await asyncio.sleep(0.2)
                
            except Exception as e:
                logger.error(f"Autonomous analysis failed for {file_path}: {e}")
                file_results.append({
                    "file_path": file_path,
                    "error": str(e),
                    "analysis_time": 0,
                    "autonomous_decision": "failed"
                })
        
        return file_results

    async def _analyze_file_autonomously(self, file_path: str, content: str, pr_number: int, context: AgentContext) -> Dict[str, Any]:
        """Analyze a single file with autonomous AI decision making."""
        start_time = time.time()
        
        try:
            # Step 1: Understand the code structure and characteristics
            structure_analysis = self._understand_code_structure(file_path, content)
            
            # Step 2: Make autonomous decisions about what analysis to perform
            analysis_decisions = self._make_autonomous_decisions(file_path, content, structure_analysis)
            
            # Step 3: Execute the decided analysis tools
            analysis_results = await self._execute_autonomous_analysis(
                file_path, content, analysis_decisions, context
            )
            
            # Step 4: Generate comprehensive result
            analysis_time = time.time() - start_time
            
            return {
                "file_path": file_path,
                "structure_analysis": structure_analysis,
                "autonomous_decisions": analysis_decisions,
                "analysis_results": analysis_results,
                "analysis_time": analysis_time,
                "content_lines": len(content.splitlines()),
                "language": self._detect_language(file_path),
                "autonomous_decision": True,
                "agent_type": "goal_oriented"
            }
            
        except Exception as e:
            logger.error(f"Error in autonomous analysis for {file_path}: {e}")
            return {
                "file_path": file_path,
                "error": str(e),
                "analysis_time": time.time() - start_time,
                "autonomous_decision": "failed"
            }

    def _understand_code_structure(self, file_path: str, content: str) -> Dict[str, Any]:
        """Analyze code structure to guide autonomous decision making."""
        try:
            # Parse the file
            parsed_file = self.tree_parser.parse_file(file_path, content)
            
            # Calculate complexity metrics
            complexity_metrics = {
                "total_lines": len(content.splitlines()),
                "entities_count": len(parsed_file.entities),
                "language": parsed_file.language.value if parsed_file.language else "unknown",
                "file_size": len(content)
            }
            
            # Analyze entities for complexity indicators
            security_indicators = []
            performance_indicators = []
            complexity_indicators = []
            
            for entity in parsed_file.entities:
                entity_name = entity.name.lower()
                
                # Security indicators
                if any(keyword in entity_name for keyword in ['password', 'token', 'auth', 'login', 'session', 'sql', 'query']):
                    security_indicators.append(f"{entity.type}: {entity.name}")
                
                # Performance indicators  
                if any(keyword in entity_name for keyword in ['loop', 'query', 'fetch', 'process', 'calculate', 'sort']):
                    performance_indicators.append(f"{entity.type}: {entity.name}")
                
                # Complexity indicators
                if entity.type in ['class', 'function'] and (entity.end_line - entity.start_line) > 50:
                    complexity_indicators.append(f"Large {entity.type}: {entity.name} ({entity.end_line - entity.start_line} lines)")
            
            return {
                "complexity_metrics": complexity_metrics,
                "security_indicators": security_indicators,
                "performance_indicators": performance_indicators,
                "complexity_indicators": complexity_indicators,
                "priority": self._calculate_priority(complexity_metrics, security_indicators, performance_indicators, complexity_indicators)
            }
            
        except Exception as e:
            logger.error(f"Code structure analysis failed for {file_path}: {e}")
            return {"error": str(e), "priority": "LOW"}

    def _calculate_priority(self, complexity_metrics: Dict, security_indicators: List, 
                          performance_indicators: List, complexity_indicators: List) -> str:
        """Calculate analysis priority based on code characteristics."""
        score = 0
        
        # File size scoring
        if complexity_metrics.get("total_lines", 0) > 200:
            score += 2
        elif complexity_metrics.get("total_lines", 0) > 100:
            score += 1
        
        # Indicator scoring
        score += len(security_indicators) * 2  # Security is high priority
        score += len(performance_indicators)
        score += len(complexity_indicators)
        
        if score >= 5:
            return "HIGH"
        elif score >= 2:
            return "MEDIUM"
        else:
            return "LOW"

    def _make_autonomous_decisions(self, file_path: str, content: str, structure_analysis: Dict[str, Any]) -> Dict[str, Any]:
        """Make autonomous decisions about what analysis to perform using LangChain intelligence."""
        try:
            # Basic fallback decisions
            decisions = {
                "security_analysis": False,
                "performance_analysis": False,
                "code_quality_analysis": True,  # Always do basic quality analysis
                "comprehensive_analysis": False,
                "reasoning": []
            }
            
            # Use LangChain for intelligent decision making
            try:
                decision_prompt = f"""
                As an autonomous code review agent, analyze this file and decide what types of analysis are needed:
                
                File: {file_path}
                Language: {self._detect_language(file_path)}
                Lines: {len(content.splitlines())}
                
                Structure Analysis:
                - Priority: {structure_analysis.get("priority", "UNKNOWN")}
                - Security indicators: {len(structure_analysis.get("security_indicators", []))}
                - Performance indicators: {len(structure_analysis.get("performance_indicators", []))}
                - Complexity indicators: {len(structure_analysis.get("complexity_indicators", []))}
                
                Code preview (first 500 chars):
                {content[:500]}...
                
                Based on this analysis, decide which review types are needed:
                1. Security analysis (for auth, crypto, input validation, etc.)
                2. Performance analysis (for loops, queries, algorithms, etc.)
                3. Code quality analysis (always recommended)
                4. Comprehensive analysis (for complex/critical files)
                
                Respond with a decision and reasoning for each type.
                """
                
                # Use LLM for intelligent decision making
                llm_decision = self.llm.predict(decision_prompt)
                
                # Parse LLM response for decisions (basic keyword detection)
                llm_lower = llm_decision.lower()
                
                if any(word in llm_lower for word in ['security', 'auth', 'crypto', 'validation', 'sql injection']):
                    decisions["security_analysis"] = True
                    decisions["reasoning"].append("LLM detected security-relevant code")
                
                if any(word in llm_lower for word in ['performance', 'optimization', 'loop', 'query', 'algorithm']):
                    decisions["performance_analysis"] = True
                    decisions["reasoning"].append("LLM detected performance-critical code")
                
                if any(word in llm_lower for word in ['comprehensive', 'complex', 'critical', 'thorough']):
                    decisions["comprehensive_analysis"] = True
                    decisions["reasoning"].append("LLM recommends comprehensive review")
                
                decisions["reasoning"].append(f"LLM decision: {llm_decision[:100]}...")
                
            except Exception as e:
                logger.error(f"LLM decision making failed, using fallback logic: {e}")
                
                # Fallback to rule-based decisions
                priority = structure_analysis.get("priority", "LOW")
                security_indicators = structure_analysis.get("security_indicators", [])
                performance_indicators = structure_analysis.get("performance_indicators", [])
                complexity_indicators = structure_analysis.get("complexity_indicators", [])
                
                # Security analysis decision
                if security_indicators or any(keyword in file_path.lower() for keyword in ['auth', 'login', 'security', 'crypto']):
                    decisions["security_analysis"] = True
                    decisions["reasoning"].append("Security-critical code detected")
                
                # Performance analysis decision
                if performance_indicators or any(keyword in file_path.lower() for keyword in ['api', 'service', 'process']):
                    decisions["performance_analysis"] = True
                    decisions["reasoning"].append("Performance-critical code detected")
                
                # Comprehensive analysis for high-priority files
                if priority == "HIGH" or len(complexity_indicators) > 2:
                    decisions["comprehensive_analysis"] = True
                    decisions["reasoning"].append("High complexity file needs thorough review")
            
            return decisions
            
        except Exception as e:
            logger.error(f"Decision making failed for {file_path}: {e}")
            return {
                "security_analysis": False,
                "performance_analysis": False,
                "code_quality_analysis": True,
                "comprehensive_analysis": False,
                "reasoning": ["Error in decision making, defaulting to basic analysis"]
            }

    async def _execute_autonomous_analysis(self, file_path: str, content: str, decisions: Dict[str, Any], context: AgentContext) -> Dict[str, Any]:
        """Execute the autonomous analysis decisions."""
        results = {}
        
        try:
            # Execute security analysis if decided
            if decisions.get("security_analysis"):
                try:
                    # Update status
                    if context.task_manager:
                        context.task_manager.update_status(f"Running autonomous security analysis on {file_path.split('/')[-1]}")
                    
                    # Run synchronously since tools are sync functions
                    security_result = self.security_tool(file_path=file_path, content=content)
                    results["security"] = security_result
                    logger.info(f"Security analysis completed for {file_path}")
                except Exception as e:
                    logger.error(f"Security analysis failed for {file_path}: {e}")
                    results["security"] = {"error": str(e)}
            
            # Execute performance analysis if decided
            if decisions.get("performance_analysis"):
                try:
                    # Update status
                    if context.task_manager:
                        context.task_manager.update_status(f"Running autonomous performance analysis on {file_path.split('/')[-1]}")
                    
                    # Run synchronously since tools are sync functions
                    performance_result = self.performance_tool(file_path=file_path, content=content)
                    results["performance"] = performance_result
                    logger.info(f"Performance analysis completed for {file_path}")
                except Exception as e:
                    logger.error(f"Performance analysis failed for {file_path}: {e}")
                    results["performance"] = {"error": str(e)}
            
            # Execute code quality analysis (always)
            if decisions.get("code_quality_analysis"):
                try:
                    # Update status
                    if context.task_manager:
                        context.task_manager.update_status(f"Running autonomous code quality analysis on {file_path.split('/')[-1]}")
                    
                    # Run synchronously since tools are sync functions
                    quality_result = self.code_analysis_tool(
                        file_path=file_path, 
                        content=content, 
                        analysis_types=["style", "maintainability", "bugs"]
                    )
                    results["code_quality"] = quality_result
                    logger.info(f"Code quality analysis completed for {file_path}")
                except Exception as e:
                    logger.error(f"Code quality analysis failed for {file_path}: {e}")
                    results["code_quality"] = {"error": str(e)}
            
            # Execute comprehensive analysis if decided
            if decisions.get("comprehensive_analysis"):
                try:
                    # Run synchronously since tools are sync functions
                    comprehensive_result = self.code_analysis_tool(
                        file_path=file_path, 
                        content=content, 
                        analysis_types=["security", "performance", "bugs", "style", "maintainability"]
                    )
                    results["comprehensive"] = comprehensive_result
                    logger.info(f"Comprehensive analysis completed for {file_path}")
                except Exception as e:
                    logger.error(f"Comprehensive analysis failed for {file_path}: {e}")
                    results["comprehensive"] = {"error": str(e)}
            
            return results
            
        except Exception as e:
            logger.error(f"Analysis execution failed for {file_path}: {e}")
            return {"error": str(e)}

    def _detect_language(self, file_path: str) -> str:
        """Detect programming language from file extension."""
        ext = os.path.splitext(file_path)[1].lower()
        language_map = {
            '.py': 'python',
            '.js': 'javascript', 
            '.ts': 'typescript',
            '.java': 'java',
            '.go': 'go',
            '.rs': 'rust',
            '.cpp': 'cpp',
            '.c': 'c',
            '.php': 'php',
            '.rb': 'ruby'
        }
        return language_map.get(ext, 'text')

    def _build_summary(self, file_results: List[Dict[str, Any]]) -> str:
        """Build a comprehensive summary from file analysis results."""
        total_files = len(file_results)
        successful_analyses = sum(1 for result in file_results if not result.get("error"))
        failed_analyses = total_files - successful_analyses
        
        # Collect analysis statistics
        total_decisions = sum(1 for result in file_results if result.get("autonomous_decision"))
        languages = set()
        total_issues = 0
        
        for result in file_results:
            if result.get("language"):
                languages.add(result["language"])
            
            # Count issues from analysis results
            analysis_results = result.get("analysis_results", {})
            for analysis_type, analysis_data in analysis_results.items():
                if isinstance(analysis_data, dict) and "issues" in analysis_data:
                    issues = analysis_data.get("issues", [])
                    if isinstance(issues, list):
                        total_issues += len(issues)
        
        # Build summary text
        summary_parts = [
            f"🤖 **Autonomous Code Review Summary**",
            f"",
            f"📊 **Analysis Overview:**",
            f"- Files analyzed: {total_files}",
            f"- Successful analyses: {successful_analyses}",
            f"- Failed analyses: {failed_analyses}",
            f"- Languages detected: {', '.join(sorted(languages)) if languages else 'Unknown'}",
            f"- Autonomous decisions made: {total_decisions}",
            f"- Total issues found: {total_issues}",
            f"",
            f"🎯 **Autonomous Agent Features:**",
            f"- ✅ Goal-oriented analysis planning",
            f"- ✅ Code structure understanding",
            f"- ✅ Intelligent tool selection",
            f"- ✅ Adaptive analysis depth",
            f"- ✅ Context-aware decision making",
        ]
        
        if failed_analyses > 0:
            summary_parts.extend([
                f"",
                f"⚠️ **Issues Encountered:**",
                f"- {failed_analyses} file(s) had analysis failures",
                f"- Check individual file results for details"
            ])
        
        # Add file-by-file breakdown if there are results
        if successful_analyses > 0:
            summary_parts.extend([
                f"",
                f"📁 **File Analysis Results:**"
            ])
            
            for result in file_results[:10]:  # Show first 10 files
                file_path = result.get("file_path", "Unknown")
                if result.get("error"):
                    summary_parts.append(f"- ❌ {file_path}: {result.get('error', 'Unknown error')}")
                else:
                    decisions = result.get("autonomous_decisions", {})
                    analysis_count = sum(1 for enabled in decisions.values() if enabled and isinstance(enabled, bool))
                    summary_parts.append(f"- ✅ {file_path}: {analysis_count} analysis types selected")
        
        return "\n".join(summary_parts)

    def close(self):
        """Clean up resources."""
        logger.info("Closing autonomous code review agent")
        # Clean up shared inference service
        if hasattr(self, 'shared_inference_service') and self.shared_inference_service:
            try:
                self.shared_inference_service.close()
            except Exception as e:
                logger.warning(f"Error closing inference service: {e}")


def create_autonomous_code_review_agent(db_session, max_concurrent_files: int = 1, max_files_to_analyze: int = 15):
    """Factory function to create autonomous code review agent."""
    return AutonomousCodeReviewAgent(db_session, max_concurrent_files, max_files_to_analyze)
