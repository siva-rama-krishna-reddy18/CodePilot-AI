import structlog

from app.agents.schemas import ImplementationPlan, RepositoryContext
from app.llm.anthropic_provider import AnthropicProvider

logger = structlog.get_logger()

SYSTEM_PROMPT = """You are an Issue Planner agent for CodePilot AI.
Your job is to convert a software issue into a detailed, actionable implementation plan.

Given the issue description and repository context, you must:
1. Summarize the problem clearly.
2. Hypothesize the root cause.
3. Identify all files that need modification.
4. Define concrete implementation steps.
5. Specify acceptance criteria.
6. Outline a test strategy.
7. Identify potential risks and dependencies.

Be specific about file paths and changes. Cite evidence from the repository context.
Return structured output following the provided schema exactly."""


async def create_implementation_plan(
    llm: AnthropicProvider,
    issue_title: str,
    issue_body: str,
    repo_context: RepositoryContext,
) -> ImplementationPlan:
    context_text = f"""## Repository Summary
{repo_context.summary}

## Languages: {', '.join(repo_context.languages)}
## Frameworks: {', '.join(repo_context.frameworks)}

## Relevant Files
"""
    for f in repo_context.relevant_files:
        context_text += f"- {f.path}: {f.reason}\n"

    if repo_context.code_snippets:
        context_text += "\n## Code Snippets\n"
        for s in repo_context.code_snippets[:10]:
            context_text += f"\n--- {s.file_path}:{s.start_line}-{s.end_line} ---\n"
            context_text += s.content + "\n"

    if repo_context.testing_conventions:
        context_text += f"\n## Testing Conventions\n{repo_context.testing_conventions}\n"

    user_prompt = f"""## Issue
Title: {issue_title}
Body: {issue_body}

{context_text}

Create a detailed implementation plan for this issue."""

    logger.info("issue_planner.planning", issue_title=issue_title)

    result = await llm.generate_structured(
        system_prompt=SYSTEM_PROMPT,
        user_prompt=user_prompt,
        output_schema=ImplementationPlan,
    )

    logger.info(
        "issue_planner.complete",
        steps=len(result.implementation_steps),
        files=len(result.relevant_files),
    )

    return result
