"""AI-powered inference service for code analysis and review."""

import asyncio
import json
import re
import structlog
from dataclasses import dataclass
from enum import Enum
from typing import Dict, List, Optional, Any, Union

from pydantic_ai import Agent
from pydantic_ai.models.openai import OpenAIModel
from pydantic_ai.models.anthropic import AnthropicModel
from pydantic_ai.providers.openai import OpenAIProvider
from pydantic_ai.providers.anthropic import AnthropicProvider

from app.core.config import settings
from app.modules.parsing.tree_sitter_parser import ParsedFile, CodeEntity
from app.modules.parsing.knowledge_graph.knowledge_graph_service import KnowledgeGraphService
from app.modules.intelligence.tools.response_formatting_tool import ResponseFormattingTool

logger = structlog.get_logger(__name__)


class AnalysisType(Enum):
    """Types of code analysis."""
    SECURITY = "security"
    PERFORMANCE = "performance"
    BUGS = "bugs"
    STYLE = "style"
    MAINTAINABILITY = "maintainability"
    DOCUMENTATION = "documentation"


@dataclass
class AnalysisContext:
    """Context for code analysis."""
    file_path: str
    content: str
    language: str
    entities: List[CodeEntity]
    pr_context: Dict[str, Any]
    knowledge_graph_context: Dict[str, Any]


@dataclass
class CodeIssue:
    """Represents a code issue found during analysis."""
    type: AnalysisType
    severity: str  # critical, high, medium, low
    line_number: Optional[int]
    column_number: Optional[int]
    title: str
    description: str
    suggestion: str
    confidence_score: int  # 0-100
    rule_id: Optional[str] = None
    code_snippet: Optional[str] = None


@dataclass
class AnalysisResult:
    """Result of code analysis."""
    file_path: str
    language: str
    issues: List[CodeIssue]
    metrics: Dict[str, Any]
    summary: str


class AIProvider(Enum):
    """Supported AI providers."""
    OPENAI = "openai"
    ANTHROPIC = "anthropic"
    OLLAMA = "ollama"


class InferenceService:
    """AI-powered inference service for code analysis."""
    
    def __init__(self):
        """Initialize the inference service."""
        logger.info("Initializing InferenceService")
        
        try:
            self.knowledge_graph = KnowledgeGraphService()
            logger.debug("Knowledge graph service initialized")
        except Exception as e:
            logger.error(f"Failed to initialize knowledge graph service: {e}")
            self.knowledge_graph = None
        
        # Initialize response formatting tool
        try:
            self.response_formatter = ResponseFormattingTool()
            logger.debug("Response formatting tool initialized")
        except Exception as e:
            logger.error(f"Failed to initialize response formatting tool: {e}")
            self.response_formatter = None
        
        try:
            self.agents = self._initialize_agents()
            logger.info(f"InferenceService initialized with {len(self.agents)} agents")
        except Exception as e:
            logger.error(f"Failed to initialize agents: {e}")
            self.agents = {}
        
    def _initialize_agents(self) -> Dict[AnalysisType, Agent]:
        """Initialize specialized AI agents for different analysis types."""
        agents = {}
        
        try:
            model = self._get_model()
            logger.info(f"Using AI model: {type(model).__name__}")
        except Exception as e:
            logger.error(f"Failed to get AI model: {e}")
            return agents
        
        # Security Analysis Agent
        try:
            # Determine if we're using a small model (Ollama)
            is_small_model = not (settings.OPENAI_API_KEY or settings.ANTHROPIC_API_KEY)
            
            if is_small_model:
                # Simplified prompts for smaller models
                agents[AnalysisType.SECURITY] = Agent(
                    model=model,
                    system_prompt="""You are a security expert. Find security vulnerabilities in code.
                    Look for: SQL injection, XSS, authentication issues, input validation problems.
                    Respond with ONLY JSON format. Be concise and direct."""
                )
            else:
                # Detailed prompts for commercial models
                agents[AnalysisType.SECURITY] = Agent(
                    model=model,
                    system_prompt="""You are a security expert specializing in code review.
                    Analyze the provided code for security vulnerabilities including:
                    - SQL injection, XSS, CSRF vulnerabilities
                    - Authentication and authorization issues
                    - Input validation problems
                    - Cryptographic issues
                    - Sensitive data exposure
                    
                    CRITICAL: You must respond with ONLY valid JSON. Do not include markdown code blocks or any explanatory text.
                    Provide specific, actionable recommendations for each issue found.
                    Rate the severity as critical, high, medium, or low.
                    Include confidence scores (0-100) for your findings."""
                )
            logger.debug("Initialized SECURITY agent")
        except Exception as e:
            logger.error(f"Failed to initialize SECURITY agent: {e}")
        
        # Performance Analysis Agent
        try:
            if is_small_model:
                agents[AnalysisType.PERFORMANCE] = Agent(
                    model=model,
                    system_prompt="""You are a performance expert. Find performance issues in code.
                    Look for: slow algorithms, memory leaks, inefficient database queries.
                    Respond with ONLY JSON format. Be specific about improvements."""
                )
            else:
                agents[AnalysisType.PERFORMANCE] = Agent(
                    model=model,
                    system_prompt="""You are a performance optimization expert.
                    Analyze the provided code for performance issues including:
                    - Inefficient algorithms and data structures
                    - Memory leaks and resource management
                    - Database query optimization
                    - Caching opportunities
                    - Concurrency and parallelization improvements
                    
                    CRITICAL: You must respond with ONLY valid JSON. Do not include markdown code blocks or any explanatory text.
                    Provide specific optimization suggestions with expected impact.
                    Consider the programming language and framework context."""
                )
            logger.debug("Initialized PERFORMANCE agent")
        except Exception as e:
            logger.error(f"Failed to initialize PERFORMANCE agent: {e}")
        
        # Bug Detection Agent
        try:
            if is_small_model:
                agents[AnalysisType.BUGS] = Agent(
                    model=model,
                    system_prompt="""You are a bug detection expert. Find bugs and errors in code.
                    Look for: null pointers, logic errors, exception handling issues.
                    Respond with ONLY JSON format. Focus on actual bugs."""
                )
            else:
                agents[AnalysisType.BUGS] = Agent(
                    model=model,
                    system_prompt="""You are a bug detection specialist.
                    Analyze the provided code for potential bugs including:
                    - Null pointer dereferences
                    - Array bounds violations
                    - Logic errors and edge cases
                    - Race conditions
                    - Exception handling issues
                    
                    CRITICAL: You must respond with ONLY valid JSON. Do not include markdown code blocks or any explanatory text.
                    Focus on actual bugs rather than style issues.
                    Provide clear explanations and fix suggestions."""
                )
            logger.debug("Initialized BUGS agent")
        except Exception as e:
            logger.error(f"Failed to initialize BUGS agent: {e}")
        
        # Code Style Agent
        try:
            if is_small_model:
                agents[AnalysisType.STYLE] = Agent(
                    model=model,
                    system_prompt="""You are a code style expert. Find style and formatting issues.
                    Look for: naming conventions, formatting, documentation problems.
                    Respond with ONLY JSON format. Be practical about suggestions."""
                )
            else:
                agents[AnalysisType.STYLE] = Agent(
                    model=model,
                    system_prompt="""You are a code style and best practices expert.
                    Analyze the provided code for style and convention issues:
                    - Naming conventions
                    - Code formatting and structure
                    - Language-specific best practices
                    - Code organization and modularity
                    - Documentation and comments
                    
                    CRITICAL: You must respond with ONLY valid JSON. Do not include markdown code blocks or any explanatory text.
                    Follow industry standards for the specific programming language."""
                )
            logger.debug("Initialized STYLE agent")
        except Exception as e:
            logger.error(f"Failed to initialize STYLE agent: {e}")
        
        # Maintainability Agent
        try:
            if is_small_model:
                agents[AnalysisType.MAINTAINABILITY] = Agent(
                    model=model,
                    system_prompt="""You are a maintainability expert. Find code that's hard to maintain.
                    Look for: complex code, tight coupling, poor design patterns.
                    Respond with ONLY JSON format. Suggest specific improvements."""
                )
            else:
                agents[AnalysisType.MAINTAINABILITY] = Agent(
                    model=model,
                    system_prompt="""You are a software maintainability expert.
                    Analyze the provided code for maintainability issues:
                    - Code complexity and readability
                    - Coupling and cohesion
                    - Design patterns and architecture
                    - Technical debt indicators
                    - Refactoring opportunities
                    
                    CRITICAL: You must respond with ONLY valid JSON. Do not include markdown code blocks or any explanatory text.
                    Suggest improvements that will make the code easier to maintain."""
                )
            logger.debug("Initialized MAINTAINABILITY agent")
        except Exception as e:
            logger.error(f"Failed to initialize MAINTAINABILITY agent: {e}")
        
        # Documentation Agent
        try:
            if is_small_model:
                agents[AnalysisType.DOCUMENTATION] = Agent(
                    model=model,
                    system_prompt="""You are a documentation expert. Find missing or poor documentation.
                    Look for: missing docstrings, unclear comments, no API docs.
                    Respond with ONLY JSON format. Be specific about what needs documentation."""
                )
            else:
                agents[AnalysisType.DOCUMENTATION] = Agent(
                    model=model,
                    system_prompt="""You are a documentation expert.
                    Analyze the provided code for documentation issues:
                    - Missing or incomplete function/class documentation
                    - Unclear or outdated comments
                    - Missing API documentation
                    - Code examples and usage patterns
                    - Documentation consistency
                    
                    CRITICAL: You must respond with ONLY valid JSON. Do not include markdown code blocks or any explanatory text.
                    Suggest improvements to make the code better documented."""
                )
            logger.debug("Initialized DOCUMENTATION agent")
        except Exception as e:
            logger.error(f"Failed to initialize DOCUMENTATION agent: {e}")
        
        logger.info(
            "Initialized AI agents",
            agent_types=[agent_type.value for agent_type in agents.keys()],
            total_agents=len(agents)
        )
        
        return agents
    
    def _get_model(self):
        """Get the configured AI model."""
        try:
            # Check if we have API keys configured
            if hasattr(settings, 'OPENAI_API_KEY') and settings.OPENAI_API_KEY:
                logger.info("Using OpenAI model")
                return OpenAIModel(
                    model_name="gpt-4o",
                    provider=OpenAIProvider(api_key=settings.OPENAI_API_KEY)
                )
            elif hasattr(settings, 'ANTHROPIC_API_KEY') and settings.ANTHROPIC_API_KEY:
                logger.info("Using Anthropic model")
                return AnthropicModel(
                    model_name="claude-3-5-sonnet-20241022",
                    provider=AnthropicProvider(api_key=settings.ANTHROPIC_API_KEY)
                )
            else:
                # Use Ollama with OpenAI-compatible API
                logger.info(f"Using Ollama model at {settings.OLLAMA_BASE_URL}")
                return OpenAIModel(
                    model_name="codellama:7b",  # Use the available model
                    provider=OpenAIProvider(
                        base_url=f"{settings.OLLAMA_BASE_URL}/v1",
                        api_key="ollama"  # Ollama doesn't need a real API key
                    )
                )
        except Exception as e:
            logger.error(f"Failed to configure AI model: {e}")
            raise
    
    async def analyze_file(
        self,
        parsed_file: ParsedFile,
        analysis_types: List[AnalysisType],
        pr_context: Optional[Dict[str, Any]] = None
    ) -> AnalysisResult:
        """Analyze a parsed file for various types of issues."""
        logger.info('aanalysis_types', analysis_types=[at.value for at in analysis_types])
        # Validate input
        logger.info(
            "Starting file analysis",
            file_path=parsed_file.file_path,
            language=parsed_file.language.value if parsed_file.language else "unknown"
        )
        # Get knowledge graph context
        kg_context = {}
        if pr_context and "pr_id" in pr_context:
            kg_context = {
                "dependencies": self.knowledge_graph.get_file_dependencies(
                    parsed_file.file_path, 
                    pr_context["pr_id"]
                ),
                "complexity": self.knowledge_graph.analyze_code_complexity(
                    pr_context["pr_id"]
                )
            }
        logger.debug(
            "Knowledge graph context retrieved",
            dependencies=kg_context.get("dependencies", []),
            complexity=kg_context.get("complexity", {})
        )
        # Create analysis context
        context = AnalysisContext(
            file_path=parsed_file.file_path,
            content=parsed_file.content,
            language=parsed_file.language.value if parsed_file.language else "unknown",
            entities=parsed_file.entities,
            pr_context=pr_context or {},
            knowledge_graph_context=kg_context
        )
        logger.debug(
            "Analysis context created",
            file_path=context.file_path,
            language=context.language,
            entities_count=len(context.entities),
            pr_context=context.pr_context,
            knowledge_graph_context=context.knowledge_graph_context
        )
        
        # Run analysis for each type
        all_issues = []
        analysis_tasks = []
        
        for analysis_type in analysis_types:
            logger.info(
                f"Preparing to analyze {analysis_type.value} issues",
                file_path=parsed_file.file_path,
                language=context.language,
                agents=list(self.agents.keys()),
                analysis_type_object=analysis_type,
                analysis_type_in_agents=analysis_type in self.agents,
                agents_dict_id=id(self.agents),
                analysis_type_id=id(analysis_type)
            )
            
            # Try multiple ways to find the agent
            agent = None
            
            # Method 1: Direct enum comparison
            if analysis_type in self.agents:
                agent = self.agents[analysis_type]
                logger.debug(f"Found agent using direct enum comparison for {analysis_type.value}")
            else:
                # Method 2: Compare by enum value
                for agent_type, agent_obj in self.agents.items():
                    if agent_type.value == analysis_type.value:
                        agent = agent_obj
                        logger.debug(f"Found agent using value comparison for {analysis_type.value}")
                        break
            
            if agent:
                logger.info(
                    f"Starting analysis for {analysis_type.value} issues",
                    file_path=parsed_file.file_path,
                    language=context.language
                )
                task = self._run_agent_analysis(agent, analysis_type, context)
                analysis_tasks.append(task)
            else:
                logger.warning(
                    f"No agent configured for analysis type {analysis_type.value}",
                    file_path=parsed_file.file_path,
                    language=context.language,
                    available_agents=[(k.value, id(k)) for k in self.agents.keys()],
                    analysis_type_details=(analysis_type.value, id(analysis_type))
                )
        # Execute all analyses concurrently
        results = await asyncio.gather(*analysis_tasks, return_exceptions=True)
        
        # Collect issues from successful analyses
        for result in results:
            if isinstance(result, list):
                all_issues.extend(result)
            elif isinstance(result, Exception):
                logger.error(f"Analysis failed: {result}")
        
        # Calculate metrics
        metrics = self._calculate_metrics(all_issues, parsed_file)
        
        # Generate summary
        summary = self._generate_summary(all_issues, metrics)
        
        return AnalysisResult(
            file_path=parsed_file.file_path,
            language=context.language,
            issues=all_issues,
            metrics=metrics,
            summary=summary
        )
    
    async def _run_agent_analysis(
        self,
        agent: Agent,
        analysis_type: AnalysisType,
        context: AnalysisContext
    ) -> List[CodeIssue]:
        """Run analysis using a specific agent."""
        try:
            logger.debug(
                f"Running agent analysis",
                analysis_type=analysis_type.value,
                file_path=context.file_path,
                language=context.language
            )
            # Prepare the prompt
            prompt = self._build_analysis_prompt(analysis_type, context)
            
            # Run the agent
            result = await agent.run(prompt)
            
            # Parse the result into CodeIssue objects
            issues = self._parse_agent_response(result.data, analysis_type)
            
            logger.debug(
                f"Agent analysis completed",
                analysis_type=analysis_type.value,
                issues_found=len(issues),
                file_path=context.file_path
            )
            
            return issues
            
        except Exception as e:
            logger.error(
                f"Agent analysis failed",
                analysis_type=analysis_type.value,
                error=str(e),
                file_path=context.file_path
            )
            return []
    
    def _build_analysis_prompt(self, analysis_type: AnalysisType, context: AnalysisContext) -> str:
        """Build a comprehensive prompt for the AI agent."""
        
        prompt_parts = [
            f"Analyze the following {context.language} code for {analysis_type.value} issues:",
            "",
            f"File: {context.file_path}",
            f"Language: {context.language}",
            "",
            "Code:",
            "```" + context.language,
            context.content,
            "```",
            "",
        ]
        
        # Add entity context
        if context.entities:
            prompt_parts.extend([
                "Code Structure:",
                "The following entities were found in this file:",
            ])
            for entity in context.entities[:10]:  # Limit to first 10 entities
                prompt_parts.append(
                    f"- {entity.type}: {entity.name} (lines {entity.start_line}-{entity.end_line})"
                )
            prompt_parts.append("")
        
        # Add knowledge graph context
        if context.knowledge_graph_context.get("dependencies"):
            prompt_parts.extend([
                "Dependencies:",
                "This file has the following relationships:",
            ])
            for dep in context.knowledge_graph_context["dependencies"][:5]:
                prompt_parts.append(
                    f"- {dep['source_entity']} {dep['relationship']} {dep['target_entity']}"
                )
            prompt_parts.append("")
        
        # Add PR context
        if context.pr_context:
            prompt_parts.extend([
                "Pull Request Context:",
                f"- PR Number: {context.pr_context.get('pr_number', 'Unknown')}",
                f"- Changes: This file is part of a pull request",
                "",
            ])
        
        prompt_parts.extend([
            "IMPORTANT: Respond with ONLY valid JSON. Do not include any markdown code blocks, explanations, or additional text.",
            "Please provide your analysis in the following JSON format:",
            "{",
            '  "issues": [',
            '    {',
            '      "line_number": 15,',
            '      "column_number": 10,',
            '      "title": "Issue title",',
            '      "description": "Detailed description of the issue",',
            '      "suggestion": "Specific suggestion to fix the issue",',
            '      "severity": "high",',
            '      "confidence_score": 85,',
            '      "rule_id": "rule_identifier",',
            '      "code_snippet": "relevant code snippet"',
            '    }',
            '  ]',
            '}',
            "",
            "Guidelines:",
            "- Only report actual issues, not false positives",
            "- Be specific about line numbers when possible",
            "- Provide actionable suggestions",
            "- Use severity levels: critical, high, medium, low",
            "- Confidence score should reflect your certainty (0-100)",
            "- Return ONLY the JSON object, no markdown or extra text",
        ])
        
        return "\n".join(prompt_parts)
    
    def _parse_agent_response(self, response: str, analysis_type: AnalysisType) -> List[CodeIssue]:
        """Parse the agent's response into CodeIssue objects."""
        try:
            # Log the raw response for debugging
            logger.debug(f"Raw agent response for {analysis_type.value}: {response[:500]}...")
            
            # Use response formatting tool if available
            if self.response_formatter:
                formatted_response = self.response_formatter(response, analysis_type.value)
                return self._convert_formatted_response_to_issues(formatted_response, analysis_type)
            
            # Fallback to original parsing logic
            # Clean and extract JSON from response
            if isinstance(response, str):
                # Extract JSON from markdown code blocks
                json_content = self._extract_json_from_response(response)
                data = json.loads(json_content)
            else:
                data = response
            
            issues = []
            for issue_data in data.get("issues", []):
                issue = CodeIssue(
                    type=analysis_type,
                    severity=issue_data.get("severity", "medium"),
                    line_number=issue_data.get("line_number"),
                    column_number=issue_data.get("column_number"),
                    title=issue_data.get("title", "Unknown issue"),
                    description=issue_data.get("description", ""),
                    suggestion=issue_data.get("suggestion", ""),
                    confidence_score=issue_data.get("confidence_score", 50),
                    rule_id=issue_data.get("rule_id"),
                    code_snippet=issue_data.get("code_snippet")
                )
                issues.append(issue)
            
            return issues
            
        except (json.JSONDecodeError, KeyError, TypeError) as e:
            logger.error(f"Failed to parse agent response for {analysis_type.value}: {e}")
            logger.error(f"Response content: {response}")
            
            # Return a default issue indicating parsing failure
            return [CodeIssue(
                type=analysis_type,
                severity="low",
                line_number=None,
                column_number=None,
                title="Response Parsing Issue",
                description=f"Could not parse AI agent response: {str(e)}",
                suggestion="Manual review may be needed for this analysis.",
                confidence_score=0,
                rule_id="parsing-error",
                code_snippet=None
            )]
    
    def _convert_formatted_response_to_issues(self, formatted_response: Dict[str, Any], analysis_type: AnalysisType) -> List[CodeIssue]:
        """Convert formatted response from formatting tool to CodeIssue objects."""
        issues = []
        for issue_data in formatted_response.get("issues", []):
            issue = CodeIssue(
                type=analysis_type,
                severity=issue_data.get("severity", "medium"),
                line_number=issue_data.get("line_number"),
                column_number=issue_data.get("column_number"),
                title=issue_data.get("title", "Unknown issue"),
                description=issue_data.get("description", ""),
                suggestion=issue_data.get("suggestion", ""),
                confidence_score=issue_data.get("confidence_score", 50),
                rule_id=issue_data.get("rule_id"),
                code_snippet=issue_data.get("code_snippet")
            )
            issues.append(issue)
        return issues
    
    def _extract_json_from_response(self, response: str) -> str:
        """Extract JSON content from a response that may contain markdown or extra text."""
        
        # Clean the response first
        response = response.strip()
        
        # First, try to extract JSON from markdown code blocks
        json_pattern = r'```(?:json)?\s*(\{.*?\})\s*```'
        matches = re.findall(json_pattern, response, re.DOTALL | re.IGNORECASE)
        if matches:
            return matches[-1].strip()  # Take the last match
        
        # Try to find JSON without code blocks but with newlines
        json_pattern_multiline = r'(\{[^}]*"issues"[^}]*\[.*?\][^}]*\})'
        matches = re.findall(json_pattern_multiline, response, re.DOTALL | re.IGNORECASE)
        if matches:
            return matches[-1].strip()
        
        # If no code blocks, try to find JSON object boundaries
        json_start = response.find('{')
        if json_start == -1:
            # No JSON found, create a basic structure
            logger.warning("No JSON structure found in response, creating empty issues array")
            return '{"issues": []}'
        
        # Find the matching closing brace
        brace_count = 0
        json_end = json_start
        for i, char in enumerate(response[json_start:], json_start):
            if char == '{':
                brace_count += 1
            elif char == '}':
                brace_count -= 1
                if brace_count == 0:
                    json_end = i + 1
                    break
        
        if brace_count == 0:
            return response[json_start:json_end].strip()
        
        # If we can't find proper JSON boundaries, try to clean up common issues
        cleaned_response = self._clean_malformed_json(response)
        return cleaned_response
    
    def _clean_malformed_json(self, response: str) -> str:
        """Clean up common JSON formatting issues."""
        
        # Remove common prefixes that might be added by AI models
        prefixes_to_remove = [
            r"Here is the JSON.*?:",
            r"Here's the analysis.*?:",
            r"Based on.*?:",
            r"After analyzing.*?:",
            r"```json",
            r"```",
            r"JSON:",
            r"Analysis:",
        ]
        
        for prefix in prefixes_to_remove:
            response = re.sub(prefix, "", response, flags=re.IGNORECASE | re.DOTALL)
        
        # Remove common suffixes
        suffixes_to_remove = [
            r"```\s*$",
            r"Overall.*$",
            r"Recommended actions.*$",
            r"Note:.*$",
        ]
        
        for suffix in suffixes_to_remove:
            response = re.sub(suffix, "", response, flags=re.IGNORECASE | re.DOTALL)
        
        # Clean up and try to find JSON again
        response = response.strip()
        json_start = response.find('{')
        json_end = response.rfind('}')
        
        if json_start != -1 and json_end != -1 and json_end > json_start:
            return response[json_start:json_end + 1]
        
        # Last resort: return empty issues
        logger.warning("Could not parse JSON from response, returning empty issues")
        return '{"issues": []}'
    
    def _calculate_metrics(self, issues: List[CodeIssue], parsed_file: ParsedFile) -> Dict[str, Any]:
        """Calculate analysis metrics."""
        severity_counts = {"critical": 0, "high": 0, "medium": 0, "low": 0}
        type_counts = {}
        
        for issue in issues:
            severity_counts[issue.severity] = severity_counts.get(issue.severity, 0) + 1
            type_name = issue.type.value
            type_counts[type_name] = type_counts.get(type_name, 0) + 1
        
        total_lines = parsed_file.metadata.get("total_lines", 0)
        issues_per_line = len(issues) / max(total_lines, 1)
        
        return {
            "total_issues": len(issues),
            "severity_distribution": severity_counts,
            "type_distribution": type_counts,
            "issues_per_line": round(issues_per_line, 4),
            "total_lines": total_lines,
            "avg_confidence": sum(issue.confidence_score for issue in issues) / max(len(issues), 1),
        }
    
    def _generate_summary(self, issues: List[CodeIssue], metrics: Dict[str, Any]) -> str:
        """Generate a human-readable summary of the analysis."""
        if not issues:
            return "No issues found in this file."
        
        severity_counts = metrics["severity_distribution"]
        
        summary_parts = [
            f"Found {metrics['total_issues']} issue(s) across {metrics['total_lines']} lines of code."
        ]
        
        if severity_counts["critical"] > 0:
            summary_parts.append(f"🔴 {severity_counts['critical']} critical issue(s) require immediate attention.")
        
        if severity_counts["high"] > 0:
            summary_parts.append(f"🟠 {severity_counts['high']} high severity issue(s) should be addressed soon.")
        
        if severity_counts["medium"] > 0:
            summary_parts.append(f"🟡 {severity_counts['medium']} medium severity issue(s) can be addressed in due course.")
        
        if severity_counts["low"] > 0:
            summary_parts.append(f"🟢 {severity_counts['low']} low severity issue(s) are minor improvements.")
        
        # Add type distribution
        type_counts = metrics["type_distribution"]
        if type_counts:
            most_common_type = max(type_counts.items(), key=lambda x: x[1])
            summary_parts.append(f"Most common issue type: {most_common_type[0]} ({most_common_type[1]} occurrences).")
        
        return " ".join(summary_parts)
    
    async def get_fix_suggestion(self, issue: CodeIssue, context: AnalysisContext) -> str:
        """Get a detailed fix suggestion for a specific issue."""
        try:
            # Use a general purpose agent for fix suggestions
            fix_agent = Agent(
                model=self._get_model(),
                system_prompt="""You are a code fix specialist. 
                Provide detailed, step-by-step instructions to fix specific code issues.
                Include example code when helpful."""
            )
            
            prompt = f"""
            Please provide a detailed fix for this code issue:
            
            Issue: {issue.title}
            Description: {issue.description}
            Severity: {issue.severity}
            Line: {issue.line_number}
            
            File: {context.file_path}
            Language: {context.language}
            
            Code context:
            ```{context.language}
            {issue.code_snippet or context.content}
            ```
            
            Please provide:
            1. Step-by-step instructions to fix the issue
            2. Example of corrected code
            3. Explanation of why this fix is recommended
            """
            
            result = await fix_agent.run(prompt)
            return result.data
            
        except Exception as e:
            logger.error(f"Failed to generate fix suggestion: {e}")
            return "Unable to generate fix suggestion at this time."
    
    def close(self):
        """Clean up resources."""
        if self.knowledge_graph:
            self.knowledge_graph.close()
