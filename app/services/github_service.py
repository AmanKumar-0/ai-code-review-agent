"""GitHub integration service for fetching repository and PR data."""

from typing import Dict, List, Optional, Any
from dataclasses import dataclass
from github import Github
from github.GithubException import GithubException
import structlog
import time

from app.core.config import settings

logger = structlog.get_logger(__name__)


@dataclass
class PRInfo:
    """Information about a pull request."""
    number: int
    title: str
    description: Optional[str]
    author: str
    base_branch: str
    head_branch: str
    state: str
    files_changed: int
    additions: int
    deletions: int
    created_at: str
    updated_at: str


@dataclass
class FileChange:
    """Information about a changed file in a PR."""
    filename: str
    status: str  # added, modified, removed, renamed
    additions: int
    deletions: int
    changes: int
    patch: Optional[str]
    content: Optional[str]
    is_truncated: bool = False
    original_lines: int = 0


class GitHubService:
    """Service for interacting with GitHub API."""
    
    def __init__(self, token: Optional[str] = None, max_lines_per_file: int = 500):
        """Initialize GitHub service with optional token and content limits."""
        self.token = token or settings.GITHUB_TOKEN
        self.client = Github(self.token) if self.token else Github()
        self.max_lines_per_file = max_lines_per_file
        self._rate_limit_remaining = None
        self._rate_limit_reset = None
    
    def _check_rate_limit(self):
        """Check and handle GitHub API rate limits."""
        try:
            rate_limit = self.client.get_rate_limit()
            self._rate_limit_remaining = rate_limit.core.remaining
            self._rate_limit_reset = rate_limit.core.reset
            
            if self._rate_limit_remaining < 10:
                wait_time = (self._rate_limit_reset - time.time()) + 10
                logger.warning(
                    f"GitHub rate limit low, waiting {wait_time} seconds",
                    remaining=self._rate_limit_remaining
                )
                time.sleep(wait_time)
                
        except Exception as e:
            logger.warning(f"Failed to check rate limit: {e}")
    
    def get_repository_info(self, repo_url: str) -> Dict[str, Any]:
        """Get repository information from GitHub."""
        try:
            self._check_rate_limit()
            
            # Extract owner/repo from URL
            repo_path = self._extract_repo_path(repo_url)
            repo = self.client.get_repo(repo_path)
            
            return {
                "name": repo.name,
                "full_name": repo.full_name,
                "owner": repo.owner.login,
                "description": repo.description,
                "language": repo.language,
                "stars": repo.stargazers_count,
                "forks": repo.forks_count,
                "is_private": repo.private,
                "default_branch": repo.default_branch,
                "created_at": repo.created_at.isoformat(),
                "updated_at": repo.updated_at.isoformat(),
                "topics": repo.get_topics()
            }
            
        except GithubException as e:
            logger.error(f"GitHub API error getting repo info: {e}")
            raise Exception(f"Failed to get repository info: {e}") from e
        except Exception as e:
            logger.error(f"Failed to get repository info: {e}")
            raise Exception(f"Failed to get repository info: {e}") from e
    
    def get_pull_request_info(self, repo_url: str, pr_number: int) -> PRInfo:
        """Get pull request information from GitHub."""
        try:
            self._check_rate_limit()
            
            repo_path = self._extract_repo_path(repo_url)
            repo = self.client.get_repo(repo_path)
            pr = repo.get_pull(pr_number)
            
            return PRInfo(
                number=pr.number,
                title=pr.title,
                description=pr.body,
                author=pr.user.login,
                base_branch=pr.base.ref,
                head_branch=pr.head.ref,
                state=pr.state,
                files_changed=pr.changed_files,
                additions=pr.additions,
                deletions=pr.deletions,
                created_at=pr.created_at.isoformat(),
                updated_at=pr.updated_at.isoformat()
            )
            
        except GithubException as e:
            logger.error(f"GitHub API error getting PR info: {e}")
            raise Exception(f"Failed to get pull request info: {e}") from e
        except Exception as e:
            logger.error(f"Failed to get pull request info: {e}")
            raise Exception(f"Failed to get pull request info: {e}") from e
    
    def get_pull_request_metadata(self, repo_url: str, pr_number: int, token: Optional[str] = None) -> Dict[str, Any]:
        """Get pull request metadata following potpie's patterns."""
        try:
            # Use provided token if available
            
            repo_path = self._extract_repo_path(repo_url)
            repo = self.client.get_repo(repo_path)
            pr = repo.get_pull(pr_number)
            
            return {
                "pr_info": {
                    "number": pr.number,
                    "title": pr.title,
                    "description": pr.body,
                    "author": pr.user.login,
                    "base_branch": pr.base.ref,
                    "head_branch": pr.head.ref,
                    "state": pr.state,
                    "files_changed": pr.changed_files,
                    "additions": pr.additions,
                    "deletions": pr.deletions,
                    "created_at": pr.created_at.isoformat(),
                    "updated_at": pr.updated_at.isoformat()
                },
                "repository": {
                    "name": repo.name,
                    "full_name": repo.full_name,
                    "owner": repo.owner.login,
                    "language": repo.language,
                    "default_branch": repo.default_branch
                },
                "context": {
                    "head_sha": pr.head.sha,
                    "base_sha": pr.base.sha,
                    "mergeable": pr.mergeable,
                    "merged": pr.merged
                }
            }
            
        except GithubException as e:
            logger.error(f"GitHub API error getting PR metadata: {e}")
            raise Exception(f"Failed to get pull request metadata: {e}") from e
        except Exception as e:
            logger.error(f"Failed to get pull request metadata: {e}")
            raise Exception(f"Failed to get pull request metadata: {e}") from e
    
    def get_pull_request_files(
        self,
        repo_url: str,
        pr_number: int,
        token: Optional[str] = None,
        include_content: bool = True,
        max_file_size: int = None
    ) -> List[FileChange]:
        """Get files changed in a pull request following potpie's patterns."""
        try:
            # Use provided token if available, following potpie's approach
            self._check_rate_limit()
            
            repo_path = self._extract_repo_path(repo_url)
            repo = self.client.get_repo(repo_path)
            pr = repo.get_pull(pr_number)
            
            max_size = max_file_size or settings.MAX_FILE_SIZE
            files = []
            
            for file in pr.get_files():
                # Skip files that are too large or binary
                if file.changes > 1000:  # Skip files with too many changes
                    logger.info(f"Skipping large file: {file.filename} ({file.changes} changes)")
                    continue
                
                content = None
                is_truncated = False
                original_lines = 0
                
                if include_content and file.status != "removed":
                    try:
                        # Get file content from the PR head
                        file_content = repo.get_contents(file.filename, ref=pr.head.sha)
                        
                        if file_content.size <= max_size:
                            raw_content = file_content.decoded_content.decode('utf-8')
                            # Apply content trimming
                            content, is_truncated, original_lines = self._trim_content(raw_content, file.filename)
                            
                            if is_truncated:
                                logger.info(f"File {file.filename} trimmed from {original_lines} to {len(content.splitlines())} lines")
                        else:
                            logger.info(f"Skipping large file: {file.filename} ({file_content.size} bytes)")
                            continue
                            
                    except GithubException as e:
                        logger.warning(f"Failed to get content for {file.filename}: {e}")
                        continue
                
                # Create FileChange object with enhanced data
                file_change = FileChange(
                    filename=file.filename,
                    status=file.status,
                    additions=file.additions,
                    deletions=file.deletions,
                    changes=file.changes,
                    patch=file.patch,
                    content=content,
                    is_truncated=is_truncated,
                    original_lines=original_lines
                )
                
                # Add additional attributes for potomie-style access
                file_change.raw_url = getattr(file, 'raw_url', None)
                files.append(file_change)
            
            logger.info(f"Retrieved {len(files)} files from PR #{pr_number}")
            return files
            
        except GithubException as e:
            logger.error(f"GitHub API error getting PR files: {e}")
            raise Exception(f"Failed to get pull request files: {e}") from e
        except Exception as e:
            logger.error(f"Failed to get pull request files: {e}")
            raise Exception(f"Failed to get pull request files: {e}") from e
    
    def _trim_content(self, content: str, file_path: str) -> tuple[str, bool, int]:
        """
        Trim file content to max_lines_per_file limit.
        Returns (trimmed_content, is_truncated, original_lines)
        """
        lines = content.splitlines()
        original_lines = len(lines)
        
        if original_lines <= self.max_lines_per_file:
            return content, False, original_lines
        
        # For code files, try to keep important parts
        if any(file_path.endswith(ext) for ext in ['.py', '.js', '.ts', '.java', '.cpp', '.go', '.rs']):
            # Keep first 200 lines (imports, classes, main functions)
            # And last 100 lines (often contain main execution)
            # And middle section around line counts
            head_lines = min(200, self.max_lines_per_file // 2)
            tail_lines = min(100, self.max_lines_per_file - head_lines - 50)
            
            trimmed_lines = lines[:head_lines]
            trimmed_lines.append(f"\n... [TRIMMED {original_lines - head_lines - tail_lines} LINES] ...\n")
            trimmed_lines.extend(lines[-tail_lines:])
            
            return '\n'.join(trimmed_lines), True, original_lines
        else:
            # For other files, just take first max_lines_per_file lines
            trimmed_lines = lines[:self.max_lines_per_file]
            trimmed_lines.append(f"\n... [TRIMMED {original_lines - self.max_lines_per_file} LINES] ...")
            
            return '\n'.join(trimmed_lines), True, original_lines

    def get_file_content(
        self,
        repo_url: str,
        file_path: str,
        ref: str = "main"
    ) -> Optional[str]:
        """Get content of a specific file from repository."""
        try:
            self._check_rate_limit()
            
            repo_path = self._extract_repo_path(repo_url)
            repo = self.client.get_repo(repo_path)
            
            try:
                file_content = repo.get_contents(file_path, ref=ref)
                content = file_content.decoded_content.decode('utf-8')
                # Apply content trimming
                trimmed_content, is_truncated, original_lines = self._trim_content(content, file_path)
                
                if is_truncated:
                    logger.info(f"File {file_path} trimmed from {original_lines} to {len(trimmed_content.splitlines())} lines")
                
                return trimmed_content
            except GithubException as e:
                if e.status == 404:
                    logger.info(f"File not found: {file_path}")
                    return None
                raise
                
        except GithubException as e:
            logger.error(f"GitHub API error getting file content: {e}")
            raise Exception(f"Failed to get file content: {e}")
        except Exception as e:
            logger.error(f"Failed to get file content: {e}")
            raise
    
    def search_code(
        self,
        query: str,
        repo_url: str,
        language: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Search for code patterns in repository."""
        try:
            self._check_rate_limit()
            
            repo_path = self._extract_repo_path(repo_url)
            search_query = f"{query} repo:{repo_path}"
            
            if language:
                search_query += f" language:{language}"
            
            results = self.client.search_code(search_query)
            
            search_results = []
            for result in results[:20]:  # Limit to first 20 results
                search_results.append({
                    "name": result.name,
                    "path": result.path,
                    "sha": result.sha,
                    "url": result.html_url,
                    "score": result.score
                })
            
            return search_results
            
        except GithubException as e:
            logger.error(f"GitHub API error searching code: {e}")
            raise Exception(f"Failed to search code: {e}")
        except Exception as e:
            logger.error(f"Failed to search code: {e}")
            raise
    
    def get_commit_info(self, repo_url: str, sha: str) -> Dict[str, Any]:
        """Get information about a specific commit."""
        try:
            self._check_rate_limit()
            
            repo_path = self._extract_repo_path(repo_url)
            repo = self.client.get_repo(repo_path)
            commit = repo.get_commit(sha)
            
            return {
                "sha": commit.sha,
                "message": commit.commit.message,
                "author": commit.commit.author.name,
                "author_email": commit.commit.author.email,
                "date": commit.commit.author.date.isoformat(),
                "url": commit.html_url,
                "stats": {
                    "additions": commit.stats.additions,
                    "deletions": commit.stats.deletions,
                    "total": commit.stats.total
                },
                "files_changed": len(commit.files)
            }
            
        except GithubException as e:
            logger.error(f"GitHub API error getting commit info: {e}")
            raise Exception(f"Failed to get commit info: {e}")
        except Exception as e:
            logger.error(f"Failed to get commit info: {e}")
            raise
    
    def create_review_comment(
        self,
        repo_url: str,
        pr_number: int,
        file_path: str,
        line_number: int,
        comment: str
    ) -> bool:
        """Create a review comment on a pull request."""
        try:
            self._check_rate_limit()
            
            repo_path = self._extract_repo_path(repo_url)
            repo = self.client.get_repo(repo_path)
            pr = repo.get_pull(pr_number)
            
            # Create review comment
            pr.create_review_comment(
                body=comment,
                commit=pr.head.sha,
                path=file_path,
                line=line_number
            )
            
            logger.info(f"Created review comment on PR #{pr_number}")
            return True
            
        except GithubException as e:
            logger.error(f"GitHub API error creating review comment: {e}")
            return False
        except Exception as e:
            logger.error(f"Failed to create review comment: {e}")
            return False
    
    def _extract_repo_path(self, repo_url: str) -> str:
        """Extract owner/repo path from GitHub URL."""
        # Remove protocol and domain
        path = repo_url.replace("https://github.com/", "")
        path = path.replace("http://github.com/", "")
        
        # Remove .git suffix if present
        if path.endswith(".git"):
            path = path[:-4]
        
        # Remove trailing slash
        path = path.rstrip("/")
        
        # Handle PR URLs - extract just the owner/repo part
        parts = path.split("/")
        if len(parts) >= 4 and parts[2] == "pull":
            # This is a PR URL like owner/repo/pull/123
            path = f"{parts[0]}/{parts[1]}"
        elif len(parts) >= 2:
            # This is a repo URL like owner/repo or owner/repo/something
            path = f"{parts[0]}/{parts[1]}"
        else:
            raise ValueError(f"Invalid GitHub repository URL: {repo_url}")
        
        # Final validation
        repo_parts = path.split("/")
        if len(repo_parts) != 2:
            raise ValueError(f"Invalid GitHub repository URL: {repo_url}")
        
        return path
    
    def get_rate_limit_status(self) -> Dict[str, Any]:
        """Get current rate limit status."""
        try:
            rate_limit = self.client.get_rate_limit()
            return {
                "core": {
                    "limit": rate_limit.core.limit,
                    "remaining": rate_limit.core.remaining,
                    "reset": rate_limit.core.reset,
                    "used": rate_limit.core.used
                },
                "search": {
                    "limit": rate_limit.search.limit,
                    "remaining": rate_limit.search.remaining,
                    "reset": rate_limit.search.reset,
                    "used": rate_limit.search.used
                }
            }
        except Exception as e:
            logger.error(f"Failed to get rate limit status: {e}")
            return {}
    
    def close(self):
        """Clean up GitHub client resources."""
        # GitHub client doesn't need explicit cleanup
        logger.debug("GitHub service closed")
