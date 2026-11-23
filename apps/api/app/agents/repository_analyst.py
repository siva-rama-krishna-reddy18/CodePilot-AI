import structlog

from app.agents.schemas import RepositoryContext
from app.llm.anthropic_provider import AnthropicProvider

logger = structlog.get_logger()

SYSTEM_PROMPT = """You are a Repository Analyst agent for CodePilot AI.
Your job is to understand a repository's structure, identify relevant files for a given issue,
and prepare context for the planning agent.

Given the repository structure and issue description, you must:
1. Identify the programming languages and frameworks used.
2. Find files most relevant to the issue.
3. Identify existing testing conventions.
4. Provide a concise repository summary.

Return structured output following the provided schema exactly."""


async def analyze_repository(
    llm: AnthropicProvider,
    repo_structure: list[dict],
    issue_title: str,
    issue_body: str,
    code_snippets: list[dict] | None = None,
) -> RepositoryContext:
    file_tree = "\n".join(
        f"{f['path']} ({f.get('type', 'blob')})" for f in repo_structure[:500]
    )

    snippets_text = ""
    if code_snippets:
        for s in code_snippets[:10]:
            snippets_text += f"\n--- {s['file_path']}:{s['start_line']}-{s['end_line']} ---\n"
            snippets_text += s["content"] + "\n"

    user_prompt = f"""## Issue
Title: {issue_title}
Body: {issue_body}

## Repository File Tree
{file_tree}

## Code Snippets
{snippets_text if snippets_text else "No code snippets retrieved yet."}

Analyze this repository in the context of the issue above.
Identify relevant files, languages, frameworks, and testing patterns."""

    logger.info("repository_analyst.analyzing", issue_title=issue_title)

    result = await llm.generate_structured(
        system_prompt=SYSTEM_PROMPT,
        user_prompt=user_prompt,
        output_schema=RepositoryContext,
    )

    logger.info(
        "repository_analyst.complete",
        relevant_files=len(result.relevant_files),
        languages=result.languages,
    )

    return result
