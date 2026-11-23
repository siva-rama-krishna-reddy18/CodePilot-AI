# CodePilot AI

AI-Powered Software Engineering Automation Platform that turns GitHub issues into pull requests with human-in-the-loop approval.

## How It Works

1. **Create a GitHub Issue** describing a bug fix or feature
2. **Sync & Start a Run** from the CodePilot dashboard
3. **AI Analyzes** the repository structure and issue context
4. **AI Generates a Plan** with implementation steps, relevant files, and risk assessment
5. **You Review & Approve** the plan (or reject and iterate)
6. **AI Writes Code** generating a unified diff patch
7. **AI Reviews Its Own Changes** checking correctness, security, and test coverage
8. **You Approve & Publish** — a pull request is created on GitHub

## Architecture

```
GitHub Issue --> CodePilot API --> AI Agent Pipeline --> Pull Request
                     |
              React Dashboard
              (human approvals)
```

| Component | Stack |
|-----------|-------|
| **Backend API** | FastAPI, SQLAlchemy (async), PostgreSQL, Redis |
| **Frontend** | React, TypeScript, Vite, Tailwind CSS, React Query |
| **AI Agents** | Anthropic Claude API (tool use for structured output) |
| **Orchestration** | LangGraph state machine, arq background workers |
| **Auth** | GitHub OAuth via GitHub App, JWT tokens |

## Project Structure

```
CodePilot-AI/
├── apps/
│   ├── api/                    # FastAPI backend
│   │   ├── app/
│   │   │   ├── agents/         # AI agent implementations
│   │   │   │   ├── repository_analyst.py
│   │   │   │   ├── issue_planner.py
│   │   │   │   ├── code_engineer.py
│   │   │   │   └── review_agent.py
│   │   │   ├── api/v1/         # REST endpoints
│   │   │   ├── auth/           # JWT + GitHub OAuth
│   │   │   ├── database/       # SQLAlchemy models & session
│   │   │   ├── github/         # GitHub App API client
│   │   │   ├── llm/            # Anthropic provider (structured output)
│   │   │   ├── orchestration/  # LangGraph workflow & state
│   │   │   └── workers/        # arq background job worker
│   │   └── alembic/            # Database migrations
│   └── web/                    # React frontend
│       └── src/
│           ├── pages/          # Dashboard, Runs, Repository pages
│           ├── services/       # API client (axios)
│           └── types/          # TypeScript interfaces
├── docker-compose.yml          # PostgreSQL, Redis, full stack
├── mcp-server/                 # MCP server integration
└── packages/                   # Shared schemas & providers
```

## AI Agent Pipeline

The platform uses four specialized AI agents orchestrated via LangGraph:

| Agent | Role |
|-------|------|
| **Repository Analyst** | Analyzes repo structure, identifies relevant files and frameworks |
| **Issue Planner** | Converts the issue into a step-by-step implementation plan |
| **Code Engineer** | Generates a unified diff patch following existing conventions |
| **Review Agent** | Independently reviews changes for correctness, security, and coverage |

Each agent uses Claude's tool use API for structured JSON output, ensuring consistent and parseable results.

## Prerequisites

- Python 3.11+
- Node.js 20+
- Docker (for PostgreSQL and Redis)
- A [GitHub App](https://docs.github.com/en/apps/creating-github-apps) with repository access
- An [Anthropic API key](https://console.anthropic.com/)

## Setup

### 1. Clone and configure

```bash
git clone https://github.com/siva-rama-krishna-reddy18/CodePilot-AI.git
cd CodePilot-AI
cp .env.example .env
# Edit .env with your credentials
```

### 2. Start infrastructure

```bash
docker compose up -d postgres redis
```

### 3. Backend

```bash
cd apps/api
pip install hatchling
pip install -e .
cp ../../.env .env   # API reads .env from its own directory
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### 4. Background worker (separate terminal)

```bash
cd apps/api
python -m arq app.workers.agent_worker.WorkerSettings
```

### 5. Frontend (separate terminal)

```bash
cd apps/web
npm install
npm run dev
```

The app will be available at **http://localhost:5173**.

## GitHub App Setup

1. Create a GitHub App at https://github.com/settings/apps/new
2. Set the callback URL to `http://localhost:5173`
3. Grant permissions: Repository contents (read/write), Issues (read), Pull requests (read/write)
4. Generate a private key and save it to `secrets/github-app.pem`
5. Install the app on your repositories
6. Fill in the GitHub credentials in `.env`

## Environment Variables

| Variable | Description |
|----------|-------------|
| `DATABASE_URL` | PostgreSQL connection (async) |
| `REDIS_URL` | Redis connection for job queue |
| `GITHUB_APP_ID` | GitHub App ID |
| `GITHUB_APP_PRIVATE_KEY_PATH` | Path to `.pem` file |
| `GITHUB_CLIENT_ID` | GitHub App OAuth client ID |
| `GITHUB_CLIENT_SECRET` | GitHub App OAuth client secret |
| `ANTHROPIC_API_KEY` | Anthropic API key |
| `LLM_MODEL` | Claude model to use (default: `claude-sonnet-5-5`) |
| `SECRET_KEY` | JWT signing secret |

## Usage

1. Open http://localhost:5173 and log in with GitHub
2. Click **Sync GitHub Repos** to import your repositories
3. Select a repository and click **Sync Issues**
4. Click **Start Run** on an issue
5. Review the AI-generated plan and click **Approve**
6. Review the generated code changes and click **Approve**
7. A pull request is created on GitHub

## Tech Stack

- **FastAPI** - Async Python web framework
- **SQLAlchemy 2.0** - Async ORM with PostgreSQL
- **React 18** - Frontend UI with TypeScript
- **Tailwind CSS** - Utility-first styling
- **React Query** - Server state management
- **Anthropic Claude** - AI model for code analysis and generation
- **LangGraph** - Agent workflow orchestration
- **arq** - Async Redis-based job queue
- **Docker** - Container infrastructure

## License

MIT
