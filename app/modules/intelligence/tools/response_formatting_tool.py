"""
Response formatting tool for consistent AI agent outputs.
Helps ensure smaller models produce properly formatted responses.
"""

import json
import re
from typing import Dict, List, Any, Optional
import structlog

logger = structlog.get_logger(__name__)


class ResponseFormattingTool:
    """Tool to format and validate AI agent responses."""
    
    name = "format_response"
    description = """Format analysis results into consistent JSON structure.
    
    This tool helps ensure AI responses are properly formatted and consistent,
    especially when working with smaller models that may not follow complex instructions.
    """
    
    def __init__(self):
        self.default_response_template = {
            "issues": [],
            "summary": "",
            "analysis_metadata": {
                "total_issues": 0,
                "severity_distribution": {"critical": 0, "high": 0, "medium": 0, "low": 0},
                "confidence_average": 0
            }
        }
    
    def __call__(
        self, 
        raw_response: str, 
        analysis_type: str = "general",
        file_path: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Format a raw AI response into a consistent JSON structure.
        
        Args:
            raw_response: Raw text response from AI model
            analysis_type: Type of analysis (security, performance, bugs, etc.)
            file_path: Optional file path being analyzed
            
        Returns:
            Formatted response dictionary
        """
        try:
            logger.info(f"Formatting response for {analysis_type} analysis")
            
            # Try to extract existing JSON first
            existing_json = self._extract_json_from_response(raw_response)
            if existing_json:
                return self._validate_and_enhance_response(existing_json, analysis_type, file_path)
            
            # If no JSON found, parse the text response
            return self._parse_text_to_json(raw_response, analysis_type, file_path)
            
        except Exception as e:
            logger.error(f"Error formatting response: {e}")
            return self._create_error_response(str(e), analysis_type, file_path)
    
    def _extract_json_from_response(self, response: str) -> Optional[Dict[str, Any]]:
        """Extract JSON from response text."""
        try:
            # Remove markdown code blocks
            json_pattern = r'```(?:json)?\s*(\{.*?\})\s*```'
            matches = re.findall(json_pattern, response, re.DOTALL | re.IGNORECASE)
            
            if matches:
                return json.loads(matches[-1])
            
            # Try to find standalone JSON
            json_start = response.find('{')
            if json_start != -1:
                # Find matching closing brace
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
                    json_str = response[json_start:json_end]
                    return json.loads(json_str)
            
            return None
            
        except (json.JSONDecodeError, ValueError) as e:
            logger.debug(f"Could not extract JSON: {e}")
            return None
    
    def _parse_text_to_json(self, text: str, analysis_type: str, file_path: Optional[str]) -> Dict[str, Any]:
        """Parse plain text response into JSON structure."""
        issues = []
        lines = text.split('\n')
        
        current_issue = None
        in_issue_block = False
        
        for line in lines:
            line = line.strip()
            
            # Look for issue indicators
            if any(keyword in line.lower() for keyword in ['issue', 'problem', 'vulnerability', 'bug', 'error']):
                if current_issue:
                    issues.append(current_issue)
                
                current_issue = {
                    "line_number": self._extract_line_number(line),
                    "column_number": None,
                    "title": self._extract_title(line),
                    "description": line,
                    "suggestion": "",
                    "severity": self._infer_severity(line),
                    "confidence_score": self._infer_confidence(line),
                    "rule_id": f"{analysis_type}-{len(issues)+1}",
                    "code_snippet": ""
                }
                in_issue_block = True
            
            elif in_issue_block and current_issue:
                # Add to description or suggestion
                if any(keyword in line.lower() for keyword in ['fix', 'solution', 'recommend', 'suggest']):
                    current_issue["suggestion"] += line + " "
                else:
                    current_issue["description"] += " " + line
        
        # Add the last issue
        if current_issue:
            issues.append(current_issue)
        
        # Create summary
        summary = self._generate_summary(issues, analysis_type)
        
        return {
            "issues": issues,
            "summary": summary,
            "analysis_metadata": {
                "total_issues": len(issues),
                "severity_distribution": self._calculate_severity_distribution(issues),
                "confidence_average": sum(issue["confidence_score"] for issue in issues) / max(len(issues), 1),
                "analysis_type": analysis_type,
                "file_path": file_path
            }
        }
    
    def _validate_and_enhance_response(
        self, 
        response: Dict[str, Any], 
        analysis_type: str, 
        file_path: Optional[str]
    ) -> Dict[str, Any]:
        """Validate and enhance existing JSON response."""
        
        # Ensure required fields exist
        if "issues" not in response:
            response["issues"] = []
        
        # Validate each issue
        for i, issue in enumerate(response["issues"]):
            if not isinstance(issue, dict):
                continue
                
            # Ensure required fields with defaults
            issue.setdefault("line_number", None)
            issue.setdefault("column_number", None)
            issue.setdefault("title", f"Issue {i+1}")
            issue.setdefault("description", "")
            issue.setdefault("suggestion", "")
            issue.setdefault("severity", "medium")
            issue.setdefault("confidence_score", 50)
            issue.setdefault("rule_id", f"{analysis_type}-{i+1}")
            issue.setdefault("code_snippet", "")
            
            # Validate severity
            if issue["severity"] not in ["critical", "high", "medium", "low"]:
                issue["severity"] = "medium"
        
        # Add metadata if missing
        if "analysis_metadata" not in response:
            response["analysis_metadata"] = {
                "total_issues": len(response["issues"]),
                "severity_distribution": self._calculate_severity_distribution(response["issues"]),
                "confidence_average": sum(issue["confidence_score"] for issue in response["issues"]) / max(len(response["issues"]), 1),
                "analysis_type": analysis_type,
                "file_path": file_path
            }
        
        # Add summary if missing
        if "summary" not in response or not response["summary"]:
            response["summary"] = self._generate_summary(response["issues"], analysis_type)
        
        return response
    
    def _extract_line_number(self, text: str) -> Optional[int]:
        """Extract line number from text."""
        line_match = re.search(r'line\s*(\d+)', text, re.IGNORECASE)
        return int(line_match.group(1)) if line_match else None
    
    def _extract_title(self, text: str) -> str:
        """Extract title from issue text."""
        # Remove common prefixes
        text = re.sub(r'^(issue|problem|vulnerability|bug|error):\s*', '', text, flags=re.IGNORECASE)
        # Take first sentence or first 80 characters
        sentences = text.split('.')
        title = sentences[0].strip()
        return title[:80] + "..." if len(title) > 80 else title
    
    def _infer_severity(self, text: str) -> str:
        """Infer severity from text content."""
        text_lower = text.lower()
        
        if any(keyword in text_lower for keyword in ['critical', 'severe', 'dangerous', 'security']):
            return "critical"
        elif any(keyword in text_lower for keyword in ['high', 'important', 'major']):
            return "high"
        elif any(keyword in text_lower for keyword in ['low', 'minor', 'trivial']):
            return "low"
        else:
            return "medium"
    
    def _infer_confidence(self, text: str) -> int:
        """Infer confidence score from text."""
        text_lower = text.lower()
        
        if any(keyword in text_lower for keyword in ['certain', 'definitely', 'clearly']):
            return 90
        elif any(keyword in text_lower for keyword in ['likely', 'probably', 'appears']):
            return 70
        elif any(keyword in text_lower for keyword in ['possible', 'might', 'could']):
            return 50
        else:
            return 60
    
    def _calculate_severity_distribution(self, issues: List[Dict[str, Any]]) -> Dict[str, int]:
        """Calculate distribution of severities."""
        distribution = {"critical": 0, "high": 0, "medium": 0, "low": 0}
        for issue in issues:
            severity = issue.get("severity", "medium")
            if severity in distribution:
                distribution[severity] += 1
        return distribution
    
    def _generate_summary(self, issues: List[Dict[str, Any]], analysis_type: str) -> str:
        """Generate a summary of the analysis."""
        if not issues:
            return f"No {analysis_type} issues found."
        
        severity_dist = self._calculate_severity_distribution(issues)
        
        summary_parts = [f"Found {len(issues)} {analysis_type} issue(s)."]
        
        if severity_dist["critical"] > 0:
            summary_parts.append(f"{severity_dist['critical']} critical issue(s) require immediate attention.")
        
        if severity_dist["high"] > 0:
            summary_parts.append(f"{severity_dist['high']} high severity issue(s) should be addressed soon.")
        
        return " ".join(summary_parts)
    
    def _create_error_response(self, error_msg: str, analysis_type: str, file_path: Optional[str]) -> Dict[str, Any]:
        """Create error response when formatting fails."""
        return {
            "issues": [{
                "line_number": None,
                "column_number": None,
                "title": "Response Formatting Error",
                "description": f"Could not format {analysis_type} analysis response: {error_msg}",
                "suggestion": "Manual review may be needed.",
                "severity": "low",
                "confidence_score": 0,
                "rule_id": "format-error",
                "code_snippet": ""
            }],
            "summary": f"Error occurred during {analysis_type} analysis formatting.",
            "analysis_metadata": {
                "total_issues": 1,
                "severity_distribution": {"critical": 0, "high": 0, "medium": 0, "low": 1},
                "confidence_average": 0,
                "analysis_type": analysis_type,
                "file_path": file_path,
                "error": True
            }
        }


def create_response_formatting_tool() -> ResponseFormattingTool:
    """Factory function to create response formatting tool."""
    return ResponseFormattingTool()
