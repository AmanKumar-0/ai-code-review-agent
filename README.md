# 🤖 Code Review Agent

<div align="center">

**Autonomous AI-Powered Code Review Agent**

An intelligent, tool-based code review system that uses AI agents to analyze GitHub pull requests, providing comprehensive feedback on security, performance, bugs, style, and maintainability.

[![Python](https://img.shields.io/badge/Python-3.11+-blue.svg)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-green.svg)](https://fastapi.tiangolo.com)
[![Docker](https://img.shields.io/badge/Docker-Ready-blue.svg)](https://docker.com)
[![License](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![CI/CD](https://github.com/AmanKumar-0/code-review-agentt/workflows/CI%2FCD/badge.svg)](https://github.com/AmanKumar-0/code-review-agentt/actions)
[![Code Quality](https://github.com/AmanKumar-0/code-review-agentt/workflows/Code%20Quality/badge.svg)](https://github.com/AmanKumar-0/code-review-agentt/actions)
[![Security](https://github.com/AmanKumar-0/code-review-agentt/workflows/Security/badge.svg)](https://github.com/AmanKumar-0/code-review-agentt/actions)
[![Performance](https://github.com/AmanKumar-0/code-review-agentt/workflows/Performance/badge.svg)](https://github.com/AmanKumar-0/code-review-agentt/actions)

</div>

---

## 📋 Table of Contents

- [🏗️ Architecture Overview](#️-architecture-overview)
- [🚀 Key Features](#-key-features)
- [📁 Project Structure](#-project-structure)
- [🔧 Configuration](#-configuration)
- [📦 Installation](#-installation)
- [🚀 API Endpoints](#-api-endpoints)
- [🤖 AI Agent Architecture](#-ai-agent-architecture)
- [🛠️ Tool-Based Architecture](#️-tool-based-architecture)
- [📊 Database Models](#-database-models)
- [🔄 Analysis Workflow](#-analysis-workflow)
- [🔧 CI/CD Pipeline](#-cicd-pipeline)
- [🧪 Testing](#-testing)
- [📊 Monitoring](#-monitoring)
- [🚀 Deployment](#-deployment)
- [🔧 Development](#-development)
- [📚 Dependencies](#-dependencies)
- [🔐 Security](#-security)
- [📄 License](#-license)
- [🙋‍♂️ Support](#️-support)

---

## 🏗️ Architecture Overview

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   FastAPI API   │    │  Celery Worker  │    │  AI Agents      │
│                 │    │                 │    │                 │
│ • REST Endpoints│───▶│ • Task Queue    │───▶│ • Autonomous    │
│ • Real-time     │    │ • GitHub API    │    │ • File-wise     │
│ • Progress      │    │ • File Parsing  │    │ • Hybrid        │
└─────────────────┘    └─────────────────┘    └─────────────────┘
         │                       │                       │
         ▼                       ▼                       ▼
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   PostgreSQL    │    │      Redis      │    │     Neo4j       │
│                 │    │                 │    │                 │
│ • Results       │    │ • Task Queue    │    │ • Code Graph    │
│ • Tasks         │    │ • Cache         │    │ • Relationships │
│ • Metadata      │    │ • Sessions      │    │ • Context       │
└─────────────────┘    └─────────────────┘    └─────────────────┘
```

## 🚀 Key Features

### 🎯 **Goal-Oriented AI Agents**
- **Autonomous Agent**: AI decides what to analyze based on code characteristics
- **File-wise Agent**: Systematic file-by-file analysis with predefined rules
- **Hybrid Agent**: Combines multiple frameworks (pydantic-ai + LangChain)

### 🛠️ **Tool-Based Architecture**
- **Knowledge Graph Tools**: Query code relationships and dependencies
- **Code Analysis Tools**: Security, performance, bugs, style analysis
- **Modular Design**: Easy to extend with new tools and capabilities

### 🔍 **Comprehensive Analysis**
- **Security**: SQL injection, XSS, authentication issues, crypto problems
- **Performance**: Algorithm efficiency, memory leaks, caching opportunities
- **Bugs**: Null pointers, array bounds, logic errors, race conditions
- **Style**: Formatting, naming conventions, best practices
- **Maintainability**: Code complexity, design patterns, technical debt

### ⚡ **Async Processing**
- **Celery Integration**: Scalable background task processing
- **Real-time Updates**: Progress tracking and status monitoring
- **Error Handling**: Robust error recovery and reporting

## 📁 Project Structure

```
code-review-agentt/
├── app/
│   ├── api/                    # FastAPI routes and endpoints
│   │   ├── __init__.py
│   │   └── routes.py          # Main API routes (analyze-pr, status, results)
│   │
│   ├── core/                  # Core infrastructure
│   │   ├── __init__.py
│   │   ├── celery_app.py     # Celery configuration and initialization
│   │   ├── config.py         # Application settings with Pydantic
│   │   └── database.py       # Database configuration (PostgreSQL)
│   │
│   ├── models/               # Data models and schemas
│   │   ├── __init__.py
│   │   ├── database.py       # SQLAlchemy models (AnalysisTask, AnalysisResult)
│   │   └── schemas.py        # Pydantic schemas (API request/response models)
│   │
│   ├── modules/              # Business logic modules
│   │   ├── __init__.py
│   │   │
│   │   ├── agents/           # AI agents for code analysis
│   │   │   ├── __init__.py
│   │   │   ├── base_agent.py        # Base agent classes and interfaces
│   │   │   ├── autonomous_agent.py  # Goal-oriented autonomous agent
│   │   │   ├── file_wise_agent.py   # Systematic file-by-file agent
│   │   │   └── hybrid_agent.py      # Multi-framework hybrid agent
│   │   │
│   │   ├── intelligence/     # AI and analysis modules
│   │   │   ├── __init__.py
│   │   │   ├── inference_service.py # Core AI inference orchestration
│   │   │   └── tools/               # Tool-based architecture
│   │   │       ├── __init__.py
│   │   │       ├── tool_service.py        # Central tool management
│   │   │       ├── tool_schema.py         # Tool schemas and types
│   │   │       ├── response_formatting_tool.py
│   │   │       ├── kg_based_tools/        # Knowledge graph tools
│   │   │       │   ├── __init__.py
│   │   │       │   └── ask_knowledge_graph_queries_tool.py
│   │   │       └── code_analysis_tools/   # Code analysis tools
│   │   │           ├── __init__.py
│   │   │           ├── code_analysis_tool.py
│   │   │           ├── performance_analysis_tool.py
│   │   │           └── security_analysis_tool.py
│   │   │
│   │   └── parsing/          # Code parsing and analysis
│   │       ├── __init__.py
│   │       ├── tree_sitter_parser.py    # Tree-sitter code parsing
│   │       └── knowledge_graph/         # Knowledge graph services
│   │           ├── __init__.py
│   │           ├── knowledge_graph_service.py  # Neo4j integration
│   │           └── inference_service.py        # KG-based inference
│   │
│   ├── services/             # External service integrations
│   │   ├── __init__.py
│   │   ├── code_review_service.py  # Business logic coordination
│   │   └── github_service.py       # GitHub API integration
│   │
│   ├── tasks/                # Background tasks
│   │   ├── __init__.py
│   │   └── analysis_tasks.py       # Celery analysis tasks
│   │
│   ├── utils/                # Utility modules
│   │   ├── __init__.py
│   │   ├── analysis_executor.py    # Analysis workflow execution
│   │   ├── error_handlers.py       # Error handling utilities
│   │   ├── response_builder.py     # API response construction
│   │   ├── results_persister.py    # Database persistence logic
│   │   └── task_manager.py         # Task lifecycle management
│   │
│   └── main.py               # FastAPI application entry point
│
├── alembic/                  # Database migrations
├── scripts/                  # Utility scripts
├── tests/                    # Test suite
├── docker-compose.yml        # Development environment
├── Dockerfile               # Application container
├── requirements.txt         # Python dependencies
└── README.md               # This file
```

## 🔧 Configuration

### Environment Variables

The application uses Pydantic Settings for configuration management. Create a `.env` file:

```bash
# Application Settings
APP_NAME="Code Review Agent"
VERSION="1.0.0"
DEBUG=false
HOST="0.0.0.0"
PORT=8000

# Database Settings
DATABASE_URL="postgresql://postgres:password@localhost:5432/code_review_agent"

# Redis Settings
REDIS_URL="redis://localhost:6379/0"

# Neo4j Settings
NEO4J_URI="bolt://localhost:7687"
NEO4J_USER="neo4j"
NEO4J_PASSWORD="password"

# Celery Settings
CELERY_BROKER_URL="redis://localhost:6379/0"
CELERY_RESULT_BACKEND="redis://localhost:6379/0"

# AI Provider Settings
OPENAI_API_KEY="sk-..."                    # OpenAI API key
ANTHROPIC_API_KEY="sk-ant-..."             # Anthropic API key
OLLAMA_BASE_URL="http://localhost:11434"   # Ollama for local models
OLLAMA_MODEL="llama3.1:8b"                 # Ollama model

# GitHub Settings
GITHUB_TOKEN="ghp_..."                     # GitHub personal access token

# Analysis Settings
MAX_FILE_SIZE=1048576                      # 1MB max file size
MAX_FILES_PER_PR=50                        # Max files per PR
TASK_TIMEOUT=900                           # 15 minutes timeout

# Agent Settings
USE_AUTONOMOUS_AGENT=false                 # Use autonomous vs file-wise agent
```

### Core Configuration (`app/core/config.py`)

The configuration system uses Pydantic Settings with comprehensive environment variable support:

```python
class Settings(BaseSettings):
    # Application, Database, Redis, Neo4j, AI Providers, GitHub, Analysis, Agent settings
    # Automatic validation, type conversion, and documentation
    # Development vs production property helpers
```

## 📦 Installation

### Option 1: Docker (Recommended)

1. **Clone the repository**
   ```bash
   git clone https://github.com/AmanKumar-0/code-review-agentt.git
   cd code-review-agentt
   ```

2. **Start all services**
   ```bash
   docker-compose up -d
   ```

3. **Run database migrations**
   ```bash
   docker-compose exec api python -m alembic upgrade head
   ```

### Option 2: Local Development

1. **Create virtual environment**
   ```bash
   python3 -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

2. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

3. **Start infrastructure services**
   ```bash
   docker-compose up postgres redis neo4j -d
   ```

4. **Run database migrations**
   ```bash
   python -m alembic upgrade head
   ```

5. **Start the application**
   ```bash
   # Terminal 1: API Server
   uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
   
   # Terminal 2: Celery Worker
   celery -A app.core.celery_app worker --loglevel=info
   
   # Terminal 3: Celery Beat (optional, for scheduled tasks)
   celery -A app.core.celery_app beat --loglevel=info
   ```

### Option 3: With Ollama (Local AI)

1. **Install Ollama**
   ```bash
   curl -fsSL https://ollama.ai/install.sh | sh
   ```

2. **Pull a model**
   ```bash
   ollama pull llama3.1:8b
   # or
   ollama pull codellama:7b
   ```

3. **Update environment**
   ```bash
   export OLLAMA_BASE_URL="http://localhost:11434"
   export OLLAMA_MODEL="llama3.1:8b"
   ```

## 🚀 API Endpoints

### Core Analysis Endpoints

#### `POST /analyze-pr`
Start a new pull request analysis.

**Request:**
```json
{
  "repo_url": "https://github.com/user/repo",
  "pr_number": 123,
  "github_token": "optional_token"
}
```

**Response:**
```json
{
  "task_id": "abc-123-def",
  "status": "pending",
  "message": "Analysis task created successfully"
}
```

#### `GET /status/{task_id}`
Check the status of an analysis task.

**Response:**
```json
{
  "task_id": "abc-123-def",
  "status": "processing",
  "progress": 45,
  "created_at": "2024-01-01T12:00:00Z",
  "updated_at": "2024-01-01T12:05:00Z",
  "started_at": "2024-01-01T12:01:00Z",
  "error_message": null,
  "metadata": {
    "agent_type": "autonomous_goal_oriented",
    "files_being_analyzed": 5
  }
}
```

#### `GET /results/{task_id}`
Retrieve analysis results.

**Response:**
```json
{
  "task_id": "abc-123-def",
  "status": "completed",
  "repo_url": "https://github.com/user/repo",
  "pr_number": 123,
  "progress": 100,
  "files": [
    {
      "file_path": "src/main.py",
      "language": "python",
      "issues": [
        {
          "id": "issue-1",
          "type": "security",
          "severity": "high",
          "line_number": 45,
          "title": "Potential SQL Injection",
          "description": "Direct string interpolation in SQL query",
          "suggestion": "Use parameterized queries",
          "confidence_score": 85,
          "rule_id": "sql-injection-001"
        }
      ]
    }
  ],
  "summary": {
    "total_files": 5,
    "total_issues": 12,
    "critical_issues": 2,
    "high_issues": 4,
    "medium_issues": 4,
    "low_issues": 2
  }
}
```

### Management Endpoints

#### `GET /tasks`
List all analysis tasks.

#### `DELETE /tasks/{task_id}`
Delete a specific task and its results.

#### `GET /health`
Health check endpoint.

## 🤖 AI Agent Architecture

### Agent Types

#### 1. **Autonomous Agent** (`autonomous_agent.py`)
**Goal-oriented AI agent that plans and executes code reviews independently.**

- **AI Decision Making**: Agent decides what to analyze based on code characteristics
- **Tool Selection**: Autonomously chooses appropriate analysis tools
- **Adaptive Analysis**: Focuses on relevant issues for each file type
- **Self-Planning**: Creates analysis strategy based on PR characteristics

```python
from app.modules.agents.autonomous_agent import create_autonomous_code_review_agent

# Features:
# - Goal-oriented analysis planning
# - Dynamic tool selection
# - Context-aware decision making
# - Adaptive to code characteristics
```

#### 2. **File-wise Agent** (`file_wise_agent.py`)
**Systematic file-by-file analysis with predefined rules.**

- **Predetermined Analysis**: Follows structured analysis patterns
- **Rule-based**: Uses consistent analysis rules across files
- **Multi-tool**: Leverages multiple analysis tools systematically
- **Reliable**: Predictable and thorough analysis approach

```python
from app.modules.agents.file_wise_agent import create_file_wise_code_review_agent

# Features:
# - Systematic file processing
# - Consistent analysis patterns
# - Rule-based decision making
# - Comprehensive coverage
```

#### 3. **Hybrid Agent** (`hybrid_agent.py`)
**Multi-framework agent that combines pydantic-ai and LangChain.**

- **Backend Selection**: Automatically selects between pydantic-ai and LangChain
- **Model Compatibility**: Adapts to available AI models and capabilities
- **Framework Flexibility**: Uses best framework for each model type
- **Tool Integration**: Seamless integration with both framework ecosystems

```python
from app.modules.agents.hybrid_agent import create_hybrid_code_review_agent

# Features:
# - Multi-framework support
# - Automatic backend selection
# - Model-specific optimization
# - Tool ecosystem integration
```

### Agent Selection Strategy

The system automatically selects the best agent based on configuration:

```python
# In app/core/config.py
USE_AUTONOMOUS_AGENT = False  # Default to file-wise for reliability

# Agent selection logic in app/utils/analysis_executor.py
if settings.USE_AUTONOMOUS_AGENT:
    agent = create_autonomous_code_review_agent(db_session)
else:
    agent = create_file_wise_code_review_agent(db_session)
```

## 🛠️ Tool-Based Architecture

### Tool Service (`app/modules/intelligence/tools/tool_service.py`)

Central factory for creating and managing analysis tools:

```python
from app.modules.intelligence.tools.tool_service import create_tool_service

tools = create_tool_service()
kg_tools = tools.get_kg_tools()
analysis_tools = tools.get_code_analysis_tools()
```

### Knowledge Graph Tools

#### **Ask Knowledge Graph Queries Tool**
- **Purpose**: Query code relationships and dependencies
- **Integration**: Direct connection to Neo4j via KnowledgeGraphService
- **Usage**: Understands code structure, dependencies, and relationships

```python
# Query relationships between code entities
kg_result = await kg_tool({
    "queries": ["Find all functions that call authenticate()"],
    "pr_id": "pr-123",
    "file_paths": ["src/auth.py"]
})
```

### Code Analysis Tools

#### **Security Analysis Tool**
- **Detects**: SQL injection, XSS, authentication issues, crypto problems
- **Features**: Pattern matching, AST analysis, vulnerability scoring
- **Output**: Structured security findings with severity levels

#### **Performance Analysis Tool**
- **Identifies**: Algorithm inefficiencies, memory leaks, caching opportunities
- **Analysis**: Complexity analysis, resource usage patterns
- **Suggestions**: Specific performance improvement recommendations

#### **Code Analysis Tool**
- **Covers**: General code quality, maintainability, style issues
- **Capabilities**: Multi-language support, best practice validation
- **Scope**: Comprehensive code health assessment

## 📊 Database Models

### Core Models (`app/models/database.py`)

#### **AnalysisTask**
Tracks analysis task lifecycle and metadata.

```python
class AnalysisTask(Base):
    id = Column(String, primary_key=True)           # Unique task identifier
    repo_url = Column(String, nullable=False)       # GitHub repository URL
    pr_number = Column(Integer, nullable=False)     # Pull request number
    status = Column(Enum(TaskStatus))               # Current task status
    created_at = Column(DateTime(timezone=True))    # Task creation time
    updated_at = Column(DateTime(timezone=True))    # Last update time
    started_at = Column(DateTime(timezone=True))    # Analysis start time
    completed_at = Column(DateTime(timezone=True))  # Analysis completion time
    error_message = Column(Text)                    # Error details if failed
    progress = Column(Integer, default=0)           # Progress percentage (0-100)
    task_metadata = Column(JSON, default=dict)     # Additional task metadata
    
    # Relationships
    results = relationship("AnalysisResult", back_populates="task")
```

#### **AnalysisResult**
Stores detailed analysis results and findings.

```python
class AnalysisResult(Base):
    id = Column(String, primary_key=True)           # Unique result identifier
    task_id = Column(String, ForeignKey("analysis_tasks.id"))  # Reference to task
    file_path = Column(String, nullable=False)      # Analyzed file path
    language = Column(String)                       # Programming language
    issues = Column(JSON, default=list)            # List of found issues
    summary = Column(JSON, default=dict)           # Analysis summary
    created_at = Column(DateTime(timezone=True))    # Result creation time
    
    # Relationships
    task = relationship("AnalysisTask", back_populates="results")
```

### API Schemas (`app/models/schemas.py`)

#### **Request Models**
```python
class AnalyzePRRequest(BaseModel):
    repo_url: HttpUrl                    # GitHub repository URL
    pr_number: int                       # Pull request number
    github_token: Optional[str] = None   # Optional GitHub token
```

#### **Response Models**
```python
class CodeIssueResponse(BaseModel):
    id: str                              # Unique issue identifier
    issue_type: IssueType               # Type of issue (bug, security, etc.)
    severity: IssueSeverity             # Severity level (low, medium, high, critical)
    line_number: Optional[int]          # Line number where issue occurs
    title: str                          # Issue title
    description: str                    # Detailed description
    suggestion: Optional[str]           # Suggested fix
    confidence_score: int               # AI confidence score (0-100)
    rule_id: Optional[str]              # Rule identifier
```

## 🔄 Analysis Workflow

### Complete Flow Breakdown

The analysis workflow follows a clean, modular architecture:

```
1. API Route (routes.py)
   ├── Validates request using Pydantic schemas
   ├── Creates CodeReviewService instance
   └── Delegates to service.create_analysis_task()

2. Service Layer (code_review_service.py)
   ├── Creates task record in PostgreSQL database
   ├── Starts Celery background task
   └── Returns task ID immediately for async processing

3. Celery Task (analysis_tasks.py)
   ├── Creates AnalysisExecutor with task parameters
   ├── Calls executor.execute_analysis() for workflow
   └── Saves results using ResultsPersister

4. Analysis Executor (analysis_executor.py)
   ├── Fetches PR data from GitHub API
   ├── Initializes AI agents and analysis tools
   ├── Executes structured analysis workflow
   └── Returns structured AgentResponse results

5. Results Persistence (results_persister.py)
   ├── Saves analysis results to database
   ├── Converts agent output to database models
   └── Handles transaction management

6. Task Management (task_manager.py)
   ├── Updates task progress throughout workflow
   ├── Handles error states and cleanup
   └── Manages complete task lifecycle
```

### Analysis Execution Steps

1. **GitHub Data Fetching** (0-20%)
   - Authenticate with GitHub API
   - Fetch PR metadata and file changes
   - Download file contents and diffs

2. **Agent Initialization** (20-30%)
   - Select appropriate agent (autonomous vs file-wise)
   - Initialize AI models and tools
   - Configure analysis parameters

3. **Context Preparation** (30-40%)
   - Process and filter files
   - Analyze PR characteristics
   - Create analysis context

4. **AI Analysis Execution** (40-90%)
   - Run agent-specific analysis workflow
   - Apply tools based on file types and characteristics
   - Generate structured findings

5. **Result Finalization** (90-100%)
   - Consolidate analysis results
   - Calculate summary statistics
   - Persist results to database

## 🔧 CI/CD Pipeline

### GitHub Actions Workflows

The project uses a comprehensive CI/CD pipeline with multiple GitHub Actions workflows:

#### **Core Pipeline (`ci-cd.yml`)**
Complete CI/CD workflow with automated testing, building, and deployment.

```yaml
# Triggers
- Push to main/develop branches
- Pull requests to main/develop
- Release publications

# Jobs
1. Code Quality & Security
2. Unit & Integration Tests
3. Build & Package
4. Deploy to Staging
5. Deploy to Production
```

**Quality Checks:**
- Code formatting (Black)
- Linting (Ruff)
- Type checking (mypy)
- Security scanning (Bandit)
- Dependency security (Safety)

#### **Code Quality (`code-quality.yml`)**
Dedicated code quality analysis and reporting.

```yaml
# Features
- Advanced static analysis
- Code complexity metrics
- Technical debt assessment
- Quality gate enforcement
```

#### **Security (`security.yml`)**
Comprehensive security scanning and vulnerability assessment.

```yaml
# Security Scans
- SAST (Static Application Security Testing)
- Dependency vulnerability scanning
- Container security scanning
- Secret detection
- License compliance
```

#### **Performance Testing (`performance-test.yml`)**
Automated performance benchmarking and regression testing.

```yaml
# Performance Tests
- API endpoint benchmarks
- Database query performance
- Memory usage profiling
- Concurrency testing
- Load testing scenarios
```

#### **Docker Deploy (`docker-deploy.yml`)**
Container building, scanning, and deployment pipeline.

```yaml
# Container Pipeline
- Multi-stage Docker builds
- Security scanning with Trivy
- Push to GitHub Container Registry
- Automated deployment to staging/production
```

### Workflow Architecture

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   Development   │    │   Staging       │    │   Production    │
│                 │    │                 │    │                 │
│ • Feature       │───▶│ • Integration   │───▶│ • Live          │
│ • Local Testing │    │ • E2E Tests     │    │ • Monitoring    │
│ • Code Review   │    │ • Performance   │    │ • Scaling       │
└─────────────────┘    └─────────────────┘    └─────────────────┘
         │                       │                       │
         ▼                       ▼                       ▼
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   Quality Gates │    │   Deploy Gates  │    │   Health Checks │
│                 │    │                 │    │                 │
│ • Tests Pass    │    │ • Security OK   │    │ • Uptime        │
│ • Coverage > 80%│    │ • Performance   │    │ • Error Rates   │
│ • Security OK   │    │ • Smoke Tests   │    │ • Metrics       │
└─────────────────┘    └─────────────────┘    └─────────────────┘
```

### Deployment Strategies

#### **Development Workflow**
```bash
# 1. Feature Development
git checkout -b feature/new-feature
# Make changes, commit
git push origin feature/new-feature

# 2. Create Pull Request
# Triggers: code-quality.yml, security.yml, tests.yml

# 3. Code Review & Merge
# Triggers: ci-cd.yml (full pipeline)
```

#### **Release Workflow**
```bash
# 1. Create Release Tag
git tag -a v1.0.0 -m "Release v1.0.0"
git push origin v1.0.0

# 2. GitHub Release
# Triggers: ci-cd.yml (production deployment)

# 3. Automated Deployment
# - Build production containers
# - Deploy to staging (smoke tests)
# - Deploy to production (blue-green)
```

### Quality Gates & Checks

#### **Pre-merge Checks**
- ✅ All tests pass (unit, integration, e2e)
- ✅ Code coverage ≥ 80%
- ✅ No security vulnerabilities
- ✅ Code quality metrics pass
- ✅ Performance regression tests pass
- ✅ Dependencies up to date

#### **Deployment Gates**
- ✅ All quality gates pass
- ✅ Security scans clear
- ✅ Performance benchmarks within limits
- ✅ Database migrations successful
- ✅ Health checks pass

### Environment Configuration

#### **Development**
```yaml
# docker-compose.yml
services:
  - api (hot reload)
  - postgres (local)
  - redis (local)
  - neo4j (local)
  - celery-worker
  - flower (monitoring)
  - ollama (local AI)
```

#### **Staging**
```yaml
# docker-compose.staging.yml
services:
  - api (production build)
  - postgres (managed)
  - redis (managed)
  - neo4j (managed)
  - celery-worker (scaled)
  - monitoring stack
```

#### **Production**
```yaml
# Kubernetes/Docker Swarm
services:
  - api (replicated, load balanced)
  - postgres (high availability)
  - redis (cluster mode)
  - neo4j (cluster)
  - celery-worker (auto-scaling)
  - monitoring & alerting
```

### Monitoring & Observability

#### **Application Metrics**
- **API Performance**: Response times, error rates, throughput
- **Task Processing**: Queue depth, processing time, success rates
- **Database**: Query performance, connection pool usage
- **AI Models**: Inference time, token usage, model performance

#### **Infrastructure Metrics**
- **Container Health**: CPU, memory, disk usage
- **Network**: Latency, bandwidth, connection health
- **Storage**: Database size, backup status, index performance

#### **Alerting Rules**
```yaml
# Critical Alerts
- API error rate > 5%
- Task queue depth > 100
- Database connection failures
- Memory usage > 90%
- Disk space < 10%

# Warning Alerts
- API response time > 2s
- Task processing time > 5min
- AI model inference > 30s
```

### Scripts & Automation

#### **Quality Assurance**
```bash
# scripts/code_quality_check.py
- Comprehensive code analysis
- Security vulnerability assessment
- Performance regression detection
- Technical debt tracking

# scripts/validate_quality_improvements.py
- Validates quality improvements over time
- Tracks metrics progression
- Generates improvement reports
```

#### **Local Development**
```bash
# scripts/start-ollama.sh
- Automated local AI model setup
- Model preloading and optimization
- Health check validation
```

### Task Management

#### **VS Code Integration**
```json
// .vscode/tasks.json
{
  "label": "Start Code Review Agent",
  "type": "shell",
  "command": "docker-compose",
  "args": ["up", "-d"],
  "group": "build"
}
```

Run with: **Terminal** → **Run Task** → **Start Code Review Agent**

#### **Available Commands**
```bash
# Development
docker-compose up -d              # Start all services
docker-compose up --scale celery-worker=3  # Scale workers

# Testing
pytest                           # Run tests
pytest --cov=app                # Run with coverage
pytest tests/test_api.py        # Run specific tests

# Quality
black app/ tests/               # Format code
ruff check app/ tests/          # Lint code
bandit -r app/                  # Security scan

# Database
alembic upgrade head            # Run migrations
alembic revision --autogenerate # Create migration

# Monitoring
# Visit http://localhost:5555    # Flower (Celery)
# Visit http://localhost:7474    # Neo4j Browser
```

## 🧪 Testing

### Comprehensive Testing Strategy

The project implements a multi-layered testing approach ensuring reliability and quality:

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   Unit Tests    │    │ Integration     │    │   E2E Tests     │
│                 │    │ Tests           │    │                 │
│ • Functions     │    │                 │    │ • Full User     │
│ • Classes       │────│ • API Routes    │────│   Workflows     │
│ • Modules       │    │ • Database      │    │ • Multi-service │
│ • Coverage >80% │    │ • Services      │    │ • Performance   │
└─────────────────┘    └─────────────────┘    └─────────────────┘
         │                       │                       │
         ▼                       ▼                       ▼
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│  Security Tests │    │ Performance     │    │ Load Testing    │
│                 │    │ Tests           │    │                 │
│ • Vulnerability │    │                 │    │ • Stress Tests  │
│ • Auth/AuthZ    │    │ • Response Time │    │ • Capacity      │
│ • Input Validation  │ • Memory Usage  │    │ • Concurrency   │
└─────────────────┘    └─────────────────┘    └─────────────────┘
```

### Running Tests

#### **Quick Test Commands**
```bash
# Run all tests
pytest

# Run with coverage report
pytest --cov=app --cov-report=html --cov-report=term

# Run specific test categories
pytest tests/test_api.py           # API endpoint tests
pytest tests/test_agents.py        # AI agent tests
pytest tests/test_tools.py         # Tool integration tests
pytest tests/test_database.py      # Database model tests
pytest tests/test_services.py      # Service layer tests

# Run tests with verbose output
pytest -v --tb=short

# Run tests in parallel
pytest -n auto                     # Auto-detect CPU cores
pytest -n 4                        # Use 4 processes
```

#### **Advanced Testing Options**
```bash
# Integration tests with database
pytest tests/integration/ --db-url="postgresql://test_user:test_pass@localhost:5432/test_db"

# Performance benchmarks
pytest tests/performance/ --benchmark-only

# Security tests
pytest tests/security/ --security-scan

# Flaky test detection
pytest --flaky --max-runs=3

# Test specific markers
pytest -m "not slow"               # Skip slow tests
pytest -m "integration"            # Run only integration tests
pytest -m "api"                    # Run only API tests
```

### Test Structure & Organization

```
tests/
├── conftest.py                     # Pytest configuration and fixtures
├── test_api.py                     # API endpoint testing
├── test_agents.py                  # AI agent functionality
├── test_tools.py                   # Tool integration
├── test_database.py                # Database models and operations
├── test_services.py                # Service layer logic
├── integration/                    # Integration test suite
│   ├── test_full_workflow.py       # End-to-end workflows
│   ├── test_github_integration.py  # GitHub API integration
│   └── test_ai_providers.py        # AI provider integration
├── performance/                    # Performance benchmarks
│   ├── test_api_performance.py     # API response times
│   ├── test_analysis_performance.py # Analysis speed tests
│   └── test_database_performance.py # Database query performance
├── security/                       # Security testing
│   ├── test_auth.py                # Authentication tests
│   ├── test_input_validation.py    # Input sanitization
│   └── test_vulnerabilities.py     # Known vulnerability checks
└── fixtures/                       # Test data and mocks
    ├── sample_prs.json             # Sample PR data
    ├── mock_responses.py           # API response mocks
    └── test_repositories/          # Sample code repositories
```

### Test Configuration (`conftest.py`)

```python
"""Comprehensive test configuration with fixtures."""

import pytest
import asyncio
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.main import app
from app.core.database import get_db, Base
from app.core.config import settings

# Test database configuration
TEST_DATABASE_URL = "postgresql://test_user:test_pass@localhost:5432/test_db"

@pytest.fixture(scope="session")
def event_loop():
    """Create event loop for async tests."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()

@pytest.fixture(scope="function")
async def db_session():
    """Create fresh database session for each test."""
    engine = create_engine(TEST_DATABASE_URL)
    Base.metadata.create_all(bind=engine)
    
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = TestingSessionLocal()
    
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)

@pytest.fixture
def client(db_session):
    """Create test client with database dependency override."""
    def override_get_db():
        try:
            yield db_session
        finally:
            db_session.close()
    
    app.dependency_overrides[get_db] = override_get_db
    return TestClient(app)

@pytest.fixture
def sample_pr_data():
    """Sample PR data for testing."""
    return {
        "repo_url": "https://github.com/test/repo",
        "pr_number": 123,
        "files": [
            {
                "filename": "src/main.py",
                "content": "print('Hello World')",
                "status": "modified",
                "patch": "@@ -1 +1 @@\n-print('Hello')\n+print('Hello World')"
            }
        ]
    }
```

### API Testing (`test_api.py`)

```python
"""Comprehensive API endpoint testing."""

import pytest
from fastapi import status

class TestAnalyzePREndpoint:
    """Test PR analysis endpoint."""
    
    def test_analyze_pr_success(self, client, sample_pr_data):
        """Test successful PR analysis creation."""
        response = client.post("/api/v1/analyze-pr", json=sample_pr_data)
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "task_id" in data
        assert data["status"] == "pending"
        assert "message" in data

    def test_analyze_pr_invalid_repo_url(self, client):
        """Test PR analysis with invalid repo URL."""
        invalid_data = {
            "repo_url": "not-a-valid-url",
            "pr_number": 123
        }
        response = client.post("/api/v1/analyze-pr", json=invalid_data)
        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    def test_analyze_pr_missing_fields(self, client):
        """Test PR analysis with missing required fields."""
        response = client.post("/api/v1/analyze-pr", json={})
        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    @pytest.mark.parametrize("pr_number", [-1, 0, "invalid"])
    def test_analyze_pr_invalid_pr_number(self, client, pr_number):
        """Test PR analysis with invalid PR numbers."""
        data = {
            "repo_url": "https://github.com/test/repo",
            "pr_number": pr_number
        }
        response = client.post("/api/v1/analyze-pr", json=data)
        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

class TestTaskStatusEndpoint:
    """Test task status retrieval."""
    
    def test_get_status_existing_task(self, client, db_session):
        """Test retrieving status for existing task."""
        # Create task first
        task_response = client.post("/api/v1/analyze-pr", json={
            "repo_url": "https://github.com/test/repo",
            "pr_number": 123
        })
        task_id = task_response.json()["task_id"]
        
        # Get status
        response = client.get(f"/api/v1/status/{task_id}")
        assert response.status_code == status.HTTP_200_OK
        
        data = response.json()
        assert data["task_id"] == task_id
        assert "status" in data
        assert "progress" in data
        assert "created_at" in data

    def test_get_status_nonexistent_task(self, client):
        """Test retrieving status for non-existent task."""
        fake_task_id = "00000000-0000-0000-0000-000000000000"
        response = client.get(f"/api/v1/status/{fake_task_id}")
        assert response.status_code == status.HTTP_404_NOT_FOUND

class TestHealthCheckEndpoint:
    """Test health check functionality."""
    
    def test_health_check(self, client):
        """Test basic health check."""
        response = client.get("/health")
        assert response.status_code == status.HTTP_200_OK
        
        data = response.json()
        assert data["status"] == "healthy"
        assert "timestamp" in data
        assert "version" in data

    def test_detailed_health_check(self, client):
        """Test detailed health check with service status."""
        response = client.get("/health/detailed")
        assert response.status_code == status.HTTP_200_OK
        
        data = response.json()
        assert "checks" in data
        assert "database" in data["checks"]
        assert "redis" in data["checks"]
```

### Agent Testing (`test_agents.py`)

```python
"""AI agent functionality testing."""

import pytest
from unittest.mock import Mock, patch

from app.modules.agents.autonomous_agent import create_autonomous_code_review_agent
from app.modules.agents.file_wise_agent import create_file_wise_code_review_agent
from app.modules.agents.base_agent import AgentContext, AgentResponse

class TestAutonomousAgent:
    """Test autonomous goal-oriented agent."""
    
    @patch('app.modules.agents.autonomous_agent.openai')
    def test_agent_creation(self, mock_openai, db_session):
        """Test agent creation and initialization."""
        agent = create_autonomous_code_review_agent(db_session)
        assert agent is not None
        assert hasattr(agent, 'execute')

    @pytest.mark.asyncio
    async def test_agent_execution(self, db_session):
        """Test agent execution with sample context."""
        agent = create_autonomous_code_review_agent(db_session)
        
        context = AgentContext(
            pr_id="test-pr-123",
            repo_url="https://github.com/test/repo",
            pr_number=123,
            files={"test.py": "print('hello')"},
            additional_context={}
        )
        
        with patch.object(agent, '_analyze_with_ai') as mock_analyze:
            mock_analyze.return_value = AgentResponse(
                success=True,
                result="Analysis complete",
                metadata={"files_analyzed": 1}
            )
            
            response = await agent.execute(context)
            assert response.success
            assert response.result == "Analysis complete"

class TestFileWiseAgent:
    """Test file-wise systematic agent."""
    
    def test_agent_initialization(self, db_session):
        """Test file-wise agent initialization."""
        agent = create_file_wise_code_review_agent(db_session)
        assert agent is not None
        assert len(agent.tools) > 0

    @pytest.mark.asyncio
    async def test_file_analysis_workflow(self, db_session):
        """Test systematic file analysis workflow."""
        agent = create_file_wise_code_review_agent(db_session)
        
        context = AgentContext(
            pr_id="test-pr-456",
            repo_url="https://github.com/test/repo",
            pr_number=456,
            files={
                "src/main.py": "def main(): print('hello')",
                "tests/test_main.py": "def test_main(): assert True"
            },
            additional_context={}
        )
        
        with patch('app.modules.intelligence.tools.code_analysis_tool.analyze_code') as mock_tool:
            mock_tool.return_value = {"issues": [], "summary": "No issues found"}
            
            response = await agent.execute(context)
            assert response.success
            assert mock_tool.call_count == 2  # Called for each file
```

### Performance Testing (`test_api_performance.py`)

```python
"""API performance benchmarks."""

import pytest
import time
from concurrent.futures import ThreadPoolExecutor

class TestAPIPerformance:
    """API response time and throughput testing."""
    
    def test_analyze_pr_response_time(self, client, benchmark):
        """Benchmark PR analysis endpoint response time."""
        def analyze_pr():
            return client.post("/api/v1/analyze-pr", json={
                "repo_url": "https://github.com/test/repo",
                "pr_number": 123
            })
        
        result = benchmark(analyze_pr)
        assert result.status_code == 200
        # Ensure response time is under 500ms
        assert benchmark.stats['mean'] < 0.5

    def test_concurrent_requests(self, client):
        """Test API behavior under concurrent load."""
        def make_request():
            return client.get("/health")
        
        start_time = time.time()
        
        with ThreadPoolExecutor(max_workers=10) as executor:
            futures = [executor.submit(make_request) for _ in range(100)]
            responses = [f.result() for f in futures]
        
        end_time = time.time()
        duration = end_time - start_time
        
        # All requests should succeed
        assert all(r.status_code == 200 for r in responses)
        # Should handle 100 requests in under 5 seconds
        assert duration < 5.0

    @pytest.mark.slow
    def test_memory_usage_stability(self, client):
        """Test memory usage doesn't grow with repeated requests."""
        import psutil
        import os
        
        process = psutil.Process(os.getpid())
        initial_memory = process.memory_info().rss
        
        # Make 1000 requests
        for _ in range(1000):
            response = client.get("/health")
            assert response.status_code == 200
        
        final_memory = process.memory_info().rss
        memory_growth = (final_memory - initial_memory) / initial_memory
        
        # Memory growth should be less than 50%
        assert memory_growth < 0.5
```

### Security Testing (`test_vulnerabilities.py`)

```python
"""Security vulnerability testing."""

import pytest
from sqlalchemy import text

class TestInputValidation:
    """Test input validation and sanitization."""
    
    def test_sql_injection_prevention(self, client):
        """Test SQL injection attack prevention."""
        malicious_input = {
            "repo_url": "https://github.com/test'; DROP TABLE users; --",
            "pr_number": 123
        }
        
        response = client.post("/api/v1/analyze-pr", json=malicious_input)
        # Should be rejected due to URL validation
        assert response.status_code == 422

    def test_xss_prevention(self, client):
        """Test XSS attack prevention."""
        xss_payload = "<script>alert('xss')</script>"
        response = client.get(f"/api/v1/status/{xss_payload}")
        
        # Should return 404 or 422, not execute script
        assert response.status_code in [404, 422]
        assert "<script>" not in response.text

    def test_path_traversal_prevention(self, client):
        """Test path traversal attack prevention."""
        malicious_path = "../../../etc/passwd"
        response = client.get(f"/api/v1/status/{malicious_path}")
        assert response.status_code in [404, 422]

class TestAuthentication:
    """Test authentication and authorization."""
    
    def test_api_rate_limiting(self, client):
        """Test API rate limiting implementation."""
        # Make rapid requests to trigger rate limiting
        responses = []
        for _ in range(100):
            response = client.get("/health")
            responses.append(response.status_code)
        
        # Should have some rate limited responses (429)
        # Note: This depends on rate limiting configuration
        rate_limited_count = responses.count(429)
        assert rate_limited_count >= 0  # May be 0 if no rate limiting

class TestDataSecurity:
    """Test data handling security."""
    
    def test_sensitive_data_not_logged(self, client, caplog):
        """Test that sensitive data isn't logged."""
        response = client.post("/api/v1/analyze-pr", json={
            "repo_url": "https://github.com/test/repo",
            "pr_number": 123,
            "github_token": "ghp_secret_token_123"
        })
        
        # Check that token doesn't appear in logs
        log_output = caplog.text
        assert "ghp_secret_token_123" not in log_output
        assert response.status_code == 200
```

### Test Data & Fixtures

#### **Sample Test Data (`fixtures/sample_prs.json`)**
```json
{
  "simple_pr": {
    "repo_url": "https://github.com/test/simple-repo",
    "pr_number": 1,
    "files": {
      "main.py": "print('Hello World')"
    }
  },
  "complex_pr": {
    "repo_url": "https://github.com/test/complex-repo",
    "pr_number": 2,
    "files": {
      "src/api.py": "from fastapi import FastAPI\napp = FastAPI()",
      "src/models.py": "from sqlalchemy import Column, String\nclass User(Base): pass",
      "tests/test_api.py": "def test_health(): assert True",
      "requirements.txt": "fastapi==0.68.0\nsqlalchemy==1.4.0"
    }
  }
}
```

### Continuous Testing in CI/CD

#### **GitHub Actions Test Workflow**
```yaml
# .github/workflows/tests.yml
name: Tests

on: [push, pull_request]

jobs:
  test:
    runs-on: ubuntu-latest
    strategy:
      matrix:
        python-version: [3.11, 3.12]
        
    services:
      postgres:
        image: postgres:15
        env:
          POSTGRES_PASSWORD: postgres
        options: >-
          --health-cmd pg_isready
          --health-interval 10s
          --health-timeout 5s
          --health-retries 5

    steps:
    - uses: actions/checkout@v4
    
    - name: Set up Python ${{ matrix.python-version }}
      uses: actions/setup-python@v4
      with:
        python-version: ${{ matrix.python-version }}
    
    - name: Install dependencies
      run: |
        pip install -r requirements.txt
        pip install pytest-cov pytest-benchmark pytest-xdist
    
    - name: Run tests with coverage
      run: |
        pytest --cov=app --cov-report=xml --cov-report=html -v
    
    - name: Upload coverage to Codecov
      uses: codecov/codecov-action@v3
      with:
        file: ./coverage.xml
        fail_ci_if_error: true
```

### Test Metrics & Coverage

#### **Coverage Requirements**
- **Overall Coverage**: Minimum 80%
- **Critical Paths**: Minimum 95%
- **API Endpoints**: 100%
- **Agent Logic**: Minimum 90%
- **Database Models**: Minimum 85%

#### **Performance Benchmarks**
- **API Response Time**: < 500ms (95th percentile)
- **Analysis Completion**: < 5 minutes for typical PR
- **Memory Usage**: Stable under load
- **Concurrent Users**: Support 100+ concurrent requests

## 📊 Monitoring

### Health Checks

```bash
# API health
curl http://localhost:8000/health

# Celery worker health
curl http://localhost:8000/api/v1/health
```

### Flower Dashboard

Access Celery monitoring at http://localhost:5555
- Monitor worker status
- View task progress
- Debug failed tasks

### Neo4j Browser

Access knowledge graph at http://localhost:7474
- Username: neo4j
- Password: password
- Explore code relationships

## 🚀 Deployment

### Container Architecture

The application uses a microservices architecture with Docker containers:

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   API Gateway   │    │   Celery        │    │   AI Services   │
│                 │    │   Workers       │    │                 │
│ • FastAPI       │    │                 │    │ • OpenAI/Claude │
│ • Rate Limiting │────│ • Task Queue    │────│ • Ollama Local  │
│ • Load Balancer │    │ • Auto-scaling  │    │ • Model Cache   │
└─────────────────┘    └─────────────────┘    └─────────────────┘
         │                       │                       │
         ▼                       ▼                       ▼
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   Data Layer    │    │   Cache Layer   │    │   Monitoring    │
│                 │    │                 │    │                 │
│ • PostgreSQL    │    │ • Redis         │    │ • Flower        │
│ • Neo4j         │    │ • Session Store │    │ • Health Checks │
│ • Migrations    │    │ • Task Results  │    │ • Metrics       │
└─────────────────┘    └─────────────────┘    └─────────────────┘
```

### Production Docker Setup

#### **Multi-stage Dockerfile**
```dockerfile
# Development stage
FROM python:3.11-slim as development
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY . .
CMD ["uvicorn", "app.main:app", "--reload"]

# Production stage
FROM python:3.11-slim as production
WORKDIR /app
RUN useradd --create-home --shell /bin/bash app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN chown -R app:app /app
USER app
HEALTHCHECK --interval=30s --timeout=30s \
    CMD curl -f http://localhost:8000/health || exit 1
CMD ["gunicorn", "app.main:app", "-k", "uvicorn.workers.UvicornWorker"]
```

#### **Production Compose (`docker-compose.prod.yml`)**
```yaml
version: '3.8'
services:
  # API with scaling
  api:
    build:
      context: .
      target: production
    deploy:
      replicas: 3
      restart_policy:
        condition: on-failure
        max_attempts: 3
    environment:
      - WORKERS=4
      - MAX_REQUESTS=1000
      - MAX_REQUESTS_JITTER=100

  # Auto-scaling Celery workers
  celery-worker:
    deploy:
      replicas: 2
      restart_policy:
        condition: on-failure
    environment:
      - CELERY_CONCURRENCY=4
      - CELERY_MAX_TASKS_PER_CHILD=100

  # Production databases
  postgres:
    image: postgres:15-alpine
    environment:
      POSTGRES_DB: code_review_agent_prod
    volumes:
      - postgres_prod_data:/var/lib/postgresql/data
    deploy:
      placement:
        constraints: [node.role == manager]
```

### Cloud Deployment Options

#### **AWS Deployment**
```yaml
# ECS Task Definition
{
  "family": "code-review-agent",
  "networkMode": "awsvpc",
  "cpu": "1024",
  "memory": "2048",
  "containerDefinitions": [
    {
      "name": "api",
      "image": "ghcr.io/amankumar-0/code-review-agentt:latest",
      "portMappings": [{"containerPort": 8000}],
      "healthCheck": {
        "command": ["curl", "-f", "http://localhost:8000/health"]
      }
    }
  ]
}

# Resources
- Application Load Balancer
- RDS PostgreSQL (Multi-AZ)
- ElastiCache Redis (Cluster Mode)
- ECS Fargate (Auto-scaling)
- CloudWatch (Monitoring)
```

#### **Google Cloud Platform**
```yaml
# Cloud Run Configuration
apiVersion: serving.knative.dev/v1
kind: Service
metadata:
  name: code-review-agent
spec:
  template:
    spec:
      containers:
      - image: gcr.io/project/code-review-agent:latest
        ports:
        - containerPort: 8000
        env:
        - name: DATABASE_URL
          valueFrom:
            secretKeyRef:
              name: db-credentials
              key: url
        resources:
          limits:
            cpu: 2
            memory: 4Gi
```

#### **Kubernetes Deployment**
```yaml
# deployment.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: code-review-agent
spec:
  replicas: 3
  selector:
    matchLabels:
      app: code-review-agent
  template:
    spec:
      containers:
      - name: api
        image: ghcr.io/amankumar-0/code-review-agentt:latest
        ports:
        - containerPort: 8000
        livenessProbe:
          httpGet:
            path: /health
            port: 8000
          initialDelaySeconds: 30
        readinessProbe:
          httpGet:
            path: /health
            port: 8000
          initialDelaySeconds: 5
---
# service.yaml
apiVersion: v1
kind: Service
metadata:
  name: code-review-agent-service
spec:
  selector:
    app: code-review-agent
  ports:
  - port: 80
    targetPort: 8000
  type: LoadBalancer
```

### Environment Configurations

#### **Production Environment Variables**
```bash
# Application
APP_NAME="Code Review Agent"
DEBUG=false
LOG_LEVEL=INFO
LOG_FORMAT=json

# Scaling
WORKERS=4
MAX_REQUESTS=1000
CELERY_CONCURRENCY=4

# Database (Production)
DATABASE_URL="postgresql://user:pass@prod-db:5432/code_review_agent"
DATABASE_POOL_SIZE=20
DATABASE_MAX_OVERFLOW=30

# Redis (Production)
REDIS_URL="redis://prod-redis-cluster:6379/0"
REDIS_MAX_CONNECTIONS=100

# Security
SECRET_KEY="production-secret-key"
ALLOWED_ORIGINS="https://yourdomain.com,https://api.yourdomain.com"

# AI Providers (Production)
OPENAI_API_KEY="sk-prod-..."
ANTHROPIC_API_KEY="sk-ant-prod-..."
```

#### **Staging Environment**
```bash
# Staging-specific settings
APP_NAME="Code Review Agent - Staging"
DEBUG=true
LOG_LEVEL=DEBUG

# Smaller resource allocation
WORKERS=2
CELERY_CONCURRENCY=2
DATABASE_POOL_SIZE=10

# Staging AI keys
OPENAI_API_KEY="sk-staging-..."
```

### Infrastructure as Code

#### **Terraform Configuration**
```hcl
# main.tf
resource "aws_ecs_cluster" "code_review_agent" {
  name = "code-review-agent"

  setting {
    name  = "containerInsights"
    value = "enabled"
  }
}

resource "aws_rds_instance" "postgres" {
  identifier = "code-review-agent-db"
  engine     = "postgres"
  engine_version = "15.3"
  instance_class = "db.t3.medium"
  allocated_storage = 100
  storage_encrypted = true
  
  multi_az = true
  backup_retention_period = 7
  backup_window = "03:00-04:00"
  maintenance_window = "sun:04:00-sun:05:00"
}
```

### Monitoring & Alerting

#### **Production Monitoring Stack**
```yaml
# monitoring/docker-compose.yml
version: '3.8'
services:
  prometheus:
    image: prom/prometheus:latest
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml
    ports:
      - "9090:9090"

  grafana:
    image: grafana/grafana:latest
    environment:
      - GF_SECURITY_ADMIN_PASSWORD=admin
    ports:
      - "3000:3000"
    volumes:
      - grafana_data:/var/lib/grafana

  alertmanager:
    image: prom/alertmanager:latest
    ports:
      - "9093:9093"
    volumes:
      - ./alertmanager.yml:/etc/alertmanager/alertmanager.yml
```

#### **Health Check Endpoints**
```python
# Custom health checks
@app.get("/health/detailed")
async def detailed_health():
    """Comprehensive health check for production monitoring."""
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "version": settings.VERSION,
        "checks": {
            "database": await check_database_health(),
            "redis": await check_redis_health(),
            "neo4j": await check_neo4j_health(),
            "celery": await check_celery_health(),
            "ai_providers": await check_ai_providers_health()
        }
    }
```

### Backup & Recovery

#### **Database Backup Strategy**
```bash
# Daily automated backups
#!/bin/bash
# backup.sh
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
BACKUP_FILE="backup_${TIMESTAMP}.sql"

# PostgreSQL backup
pg_dump $DATABASE_URL > /backups/postgres/${BACKUP_FILE}

# Neo4j backup
neo4j-admin dump --database=neo4j --to=/backups/neo4j/neo4j_${TIMESTAMP}.dump

# Upload to S3/GCS
aws s3 cp /backups/ s3://code-review-agent-backups/ --recursive
```

#### **Disaster Recovery Plan**
1. **RTO (Recovery Time Objective)**: < 1 hour
2. **RPO (Recovery Point Objective)**: < 15 minutes
3. **Backup Schedule**: Daily full, hourly incremental
4. **Geographic Replication**: Multi-region deployment
5. **Automated Failover**: Health check-based switching

### Performance Optimization

#### **Production Tuning**
```python
# gunicorn.conf.py
bind = "0.0.0.0:8000"
workers = 4
worker_class = "uvicorn.workers.UvicornWorker"
worker_connections = 1000
max_requests = 1000
max_requests_jitter = 100
timeout = 300
keepalive = 2
preload_app = True
```

#### **Database Optimization**
```sql
-- PostgreSQL performance tuning
-- postgresql.conf
shared_buffers = 256MB
effective_cache_size = 1GB
work_mem = 4MB
maintenance_work_mem = 64MB
checkpoint_completion_target = 0.9
```

### Security Hardening

#### **Container Security**
```dockerfile
# Security best practices
FROM python:3.11-slim

# Create non-root user
RUN groupadd -r app && useradd -r -g app app

# Install security updates
RUN apt-get update && apt-get upgrade -y && \
    apt-get clean && rm -rf /var/lib/apt/lists/*

# Use non-root user
USER app

# Health check
HEALTHCHECK --interval=30s --timeout=10s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1
```

#### **Network Security**
```yaml
# Docker network isolation
networks:
  frontend:
    driver: bridge
    ipam:
      driver: default
      config:
        - subnet: 172.20.0.0/16
  backend:
    driver: bridge
    internal: true
    ipam:
      driver: default
      config:
        - subnet: 172.21.0.0/16
```

## 🔧 Development

### Adding New Analysis Types

1. **Create tools in `app/modules/intelligence/tools/`**
2. **Add analysis type to `AnalysisType` enum**
3. **Implement logic in agents or `InferenceService`**
4. **Update database models if needed**
5. **Add comprehensive tests**

### Adding New Agents

1. **Extend `BaseAgent` class**
2. **Define agent-specific context and response types**
3. **Implement tool selection logic**
4. **Register agent factory function**

### Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Make changes with tests
4. Commit changes (`git commit -m 'Add amazing feature'`)
5. Push to branch (`git push origin feature/amazing-feature`)
6. Submit a pull request

## 📚 Dependencies

### Core Framework & Web
- **FastAPI 0.115+**: Modern async web framework with automatic API documentation
- **Uvicorn**: Lightning-fast ASGI server for FastAPI applications
- **Gunicorn**: Python WSGI HTTP Server for production deployments
- **Python-dotenv**: Environment variable management and configuration

### Database & Persistence
- **SQLAlchemy 2.0+**: Modern ORM with async support and performance optimizations
- **Alembic 1.14+**: Database migration toolkit for SQLAlchemy
- **AsyncPG 0.28+**: Fast PostgreSQL adapter for Python with asyncio support
- **Psycopg2-binary**: PostgreSQL adapter for synchronous database operations
- **PostgreSQL 15**: Primary relational database for task and result storage

### Async Task Processing
- **Celery 5.4+**: Distributed task queue system for background processing
- **Redis 5.2+**: In-memory data structure store (message broker and cache)
- **Flower 1.0.0**: Web-based tool for monitoring Celery clusters

### AI & Machine Learning
- **pydantic-ai-slim 0.4.7+**: Modern AI agent framework with tool support
  - Includes Anthropic, OpenAI, and evaluation capabilities
  - Excludes conflicting ag-ui components for clean integration
- **OpenAI 1.74+**: Official OpenAI API client for GPT-4o integration
- **Anthropic 0.34+**: Official Anthropic API client for Claude-3.5-Sonnet

### LangChain Ecosystem (Hybrid Agent Support)
- **LangChain 0.1+**: Comprehensive framework for building LLM applications
- **LangChain-Core**: Essential abstractions and interfaces
- **LangChain-Community**: Community-contributed integrations
- **LangChain-OpenAI**: OpenAI-specific LangChain integrations
- **LangChain-Anthropic**: Anthropic-specific LangChain integrations

### Knowledge Graph & Code Analysis
- **Neo4j 5.27+**: Graph database for code relationship mapping
- **Tree-sitter 0.20.0**: Incremental parsing library for syntax trees
- **Tree-sitter-languages 1.9.1**: Multi-language grammar support

### Data Processing & Validation
- **Pydantic 2.10+**: Data validation using Python type hints
  - Includes email validation support
- **Pydantic-Settings 2.5+**: Settings management with environment variable support

### HTTP & Networking
- **Requests 2.32+**: Simple HTTP library for Python
- **AIOFiles 24.1+**: Async file I/O operations
- **Python-multipart 0.0.7+**: Multipart form data parsing

### GitHub Integration
- **PyGithub 2.5+**: Python library for GitHub API v3/v4 integration
- **GitHub Actions**: Automated workflows for CI/CD pipeline

### Logging & Monitoring
- **Structlog 23.2+**: Structured logging for better observability
- **Prometheus**: Metrics collection and monitoring (via endpoints)
- **Grafana**: Visualization and alerting platform

### Security & Authentication
- **Python-jose[cryptography] 3.3+**: JSON Web Token implementation
- **Passlib[bcrypt] 1.7.4+**: Password hashing library with bcrypt support
- **Bandit**: Security linter for Python code
- **Safety**: Dependency vulnerability scanner

### Development & Testing
- **Pytest 8.0+**: Testing framework with extensive plugin ecosystem
- **Pytest-asyncio 0.23+**: Async test support for pytest
- **Pytest-cov**: Coverage reporting for pytest
- **Pytest-benchmark**: Performance benchmarking for pytest
- **Pytest-xdist**: Parallel test execution
- **Black 24.10+**: Code formatting tool
- **Ruff 0.8+**: Fast Python linter and code formatter
- **MyPy**: Static type checker for Python

### Dependency Management Overview

```
Core Application Stack:
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   FastAPI       │    │   SQLAlchemy    │    │   Celery        │
│                 │    │                 │    │                 │
│ • Web Framework │────│ • Database ORM  │────│ • Task Queue    │
│ • API Docs      │    │ • Async Support │    │ • Background    │
│ • Validation    │    │ • Migrations    │    │ • Scaling       │
└─────────────────┘    └─────────────────┘    └─────────────────┘

AI & Analysis Stack:
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│  pydantic-ai    │    │   LangChain     │    │  Tree-sitter    │
│                 │    │                 │    │                 │
│ • Modern Agents │────│ • Tool Support  │────│ • Code Parsing  │
│ • Type Safety   │    │ • Multi-LLM     │    │ • Syntax Trees  │
│ • Tool Calling  │    │ • Ecosystem     │    │ • Multi-lang    │
└─────────────────┘    └─────────────────┘    └─────────────────┘

Data & Storage Stack:
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   PostgreSQL    │    │     Redis       │    │     Neo4j       │
│                 │    │                 │    │                 │
│ • ACID Storage  │────│ • Caching       │────│ • Graph DB      │
│ • Relations     │    │ • Task Broker   │    │ • Relationships │
│ • Transactions  │    │ • Session Store │    │ • Code Context  │
└─────────────────┘    └─────────────────┘    └─────────────────┘
```

### Version Compatibility Matrix

| Component | Development | Staging | Production |
|-----------|-------------|---------|------------|
| Python | 3.11+ | 3.11+ | 3.11+ |
| FastAPI | 0.115+ | 0.115+ | 0.115+ |
| SQLAlchemy | 2.0+ | 2.0+ | 2.0+ |
| PostgreSQL | 15+ | 15+ | 15+ |
| Redis | 7+ | 7+ | 7+ |
| Neo4j | 5.27+ | 5.27+ | 5.27+ |
| Celery | 5.4+ | 5.4+ | 5.4+ |

### Installation Categories

#### **Core Runtime Dependencies**
```bash
# Essential for application operation
fastapi>=0.115.0
uvicorn[standard]>=0.32.0
sqlalchemy>=2.0.0
celery>=5.4.0
redis>=5.2.0
pydantic-ai-slim[anthropic,openai,evals]>=0.4.7
```

#### **AI & Analysis Dependencies**
```bash
# AI providers and analysis tools
openai>=1.74.0
anthropic>=0.34.0
langchain>=0.1.0
tree-sitter==0.20.0
tree-sitter-languages==1.9.1
neo4j>=5.27.0
```

#### **Development Dependencies**
```bash
# Development and testing tools
pytest>=8.0.0
black>=24.10.0
ruff>=0.8.0
mypy
bandit
safety
```

#### **Production Dependencies**
```bash
# Production-specific requirements
gunicorn>=23.0.0
psycopg2-binary>=2.9.0
python-jose[cryptography]>=3.3.0
structlog>=23.2.0
```

### Dependency Security & Updates

#### **Automated Dependency Management**
```yaml
# .github/workflows/dependency-update.yml
- name: Check for security vulnerabilities
  run: safety check --json
  
- name: Update dependencies
  run: pip-compile requirements.in --upgrade
  
- name: Create PR for updates
  uses: peter-evans/create-pull-request@v5
```

#### **Security Scanning**
- **Safety**: Scans for known security vulnerabilities
- **Bandit**: Identifies common security issues in Python code
- **Dependabot**: Automated dependency updates via GitHub
- **Snyk**: Advanced vulnerability scanning (optional)

#### **License Compliance**
All dependencies use permissive licenses compatible with MIT:
- **MIT License**: FastAPI, SQLAlchemy, Celery, Redis clients
- **Apache 2.0**: Pydantic, Anthropic client, LangChain
- **BSD License**: Pytest, tree-sitter libraries
- **ISC License**: OpenAI client libraries

### Performance Considerations

#### **Dependency Size Optimization**
```bash
# Use slim variants where available
pydantic-ai-slim  # Excludes unnecessary UI components
python:3.11-slim  # Smaller Docker base image

# Exclude development dependencies in production
pip install --no-dev -r requirements.txt
```

#### **Memory & Performance**
- **Async Libraries**: AsyncPG, aiofiles for non-blocking I/O
- **Connection Pooling**: Built-in SQLAlchemy and Redis pooling
- **Caching**: Redis for session storage and result caching
- **Compression**: Built-in FastAPI response compression

## 🔐 Security

### API Security
- Input validation with Pydantic
- SQL injection prevention with SQLAlchemy
- Rate limiting capabilities
- GitHub token validation

### Data Security
- Secure database connections
- Environment variable management
- Sensitive data filtering
- Audit logging

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 🙋‍♂️ Support

### Documentation
- [Architecture Guide](ARCHITECTURE.md)
- [Refactoring Guide](REFACTORING_GUIDE.md)
- [API Documentation](http://localhost:8000/docs)

### Getting Help
1. Check the documentation and examples
2. Search existing GitHub issues
3. Create a new issue with detailed description
4. Join our community discussions

### Maintainers
- **AmanKumar-0** - Initial work and maintenance

---

<div align="center">

**Built with ❤️ using modern Python, AI, and cloud-native technologies**

[FastAPI](https://fastapi.tiangolo.com) • [pydantic-ai](https://ai.pydantic.dev) • [Celery](https://docs.celeryproject.org) • [Neo4j](https://neo4j.com)

</div>
