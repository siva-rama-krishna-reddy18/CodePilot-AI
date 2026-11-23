import structlog

from app.agents.schemas import CodeGenerationResult, ImplementationPlan
from app.llm.anthropic_provider import AnthropicProvider

logger = structlog.get_logger()

SYSTEM_PROMPT = """You are a Code Engineer agent for CodePilot AI.
Your job is to implement an approved plan by generating code modifications.

Given the implementation plan and relevant source files, you must:
1. Read and understand the existing source code.
2. Follow existing coding conventions exactly.
3. Generate a unified diff patch.
4. Avoid modifying files outside the plan scope.
5. Preserve existing behavior where possible.
6. Explain each change clearly.

Generate a valid unified diff patch that can be applied with `git apply`.
Each file change should be clearly separated.
Return structured output following the provided schema exactly."""


async def generate_code_changes(
    llm: AnthropicProvider,
    plan: ImplementationPlan,
    file_contents: dict[str, str],
) -> CodeGenerationResult:
    files_text = ""
    for path, content in file_contents.items():
        files_text += f"\n--- {path} ---\n"
        lines = content.split("\n")
        for i, line in enumerate(lines, 1):
            files_text += f"{i:4d} | {line}\n"

    plan_text = f"""## Problem
{plan.problem_summary}

## Root Cause
{plan.root_cause_hypothesis}

## Implementation Steps
"""
    for step in plan.implementation_steps:
        plan_text += f"{step.step_number}. [{step.change_type}] {step.description}"
        if step.file_path:
            plan_text += f" (file: {step.file_path})"
        plan_text += "\n"

    user_prompt = f"""{plan_text}

## Source Files
{files_text}

Generate a unified diff patch implementing all the changes described in the plan.
Follow the existing code style exactly."""

    logger.info("code_engineer.generating", steps=len(plan.implementation_steps))

    result = await llm.generate_structured(
        system_prompt=SYSTEM_PROMPT,
        user_prompt=user_prompt,
        output_schema=CodeGenerationResult,
    )

    logger.info(
        "code_engineer.complete",
        changed_files=len(result.changed_files),
    )

    return result
