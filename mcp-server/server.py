import json
import subprocess
from pathlib import Path

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import TextContent, Tool

app = Server("codepilot-mcp")


@app.list_tools()
async def list_tools() -> list[Tool]:
    return [
        Tool(
            name="list_files",
            description="List files in a repository directory",
            inputSchema={
                "type": "object",
                "properties": {
                    "workspace_path": {"type": "string", "description": "Path to the workspace"},
                    "directory": {
                        "type": "string",
                        "description": "Subdirectory to list (default: root)",
                        "default": ".",
                    },
                },
                "required": ["workspace_path"],
            },
        ),
        Tool(
            name="read_file",
            description="Read contents of a file",
            inputSchema={
                "type": "object",
                "properties": {
                    "workspace_path": {"type": "string"},
                    "file_path": {"type": "string", "description": "Relative path to the file"},
                },
                "required": ["workspace_path", "file_path"],
            },
        ),
        Tool(
            name="search_code",
            description="Search for code patterns using ripgrep",
            inputSchema={
                "type": "object",
                "properties": {
                    "workspace_path": {"type": "string"},
                    "pattern": {"type": "string", "description": "Search pattern (regex)"},
                    "file_glob": {
                        "type": "string",
                        "description": "File glob pattern (e.g. '*.py')",
                        "default": "",
                    },
                },
                "required": ["workspace_path", "pattern"],
            },
        ),
        Tool(
            name="get_repository_structure",
            description="Return the repository directory tree",
            inputSchema={
                "type": "object",
                "properties": {
                    "workspace_path": {"type": "string"},
                    "max_depth": {"type": "integer", "default": 3},
                },
                "required": ["workspace_path"],
            },
        ),
        Tool(
            name="run_tests",
            description="Execute tests in the workspace",
            inputSchema={
                "type": "object",
                "properties": {
                    "workspace_path": {"type": "string"},
                    "test_command": {"type": "string", "description": "Test command to run"},
                    "timeout": {"type": "integer", "default": 120},
                },
                "required": ["workspace_path", "test_command"],
            },
        ),
        Tool(
            name="git_diff",
            description="Show git diff in the workspace",
            inputSchema={
                "type": "object",
                "properties": {
                    "workspace_path": {"type": "string"},
                },
                "required": ["workspace_path"],
            },
        ),
        Tool(
            name="git_status",
            description="Show git status in the workspace",
            inputSchema={
                "type": "object",
                "properties": {
                    "workspace_path": {"type": "string"},
                },
                "required": ["workspace_path"],
            },
        ),
    ]


def _validate_path(workspace_path: str, relative_path: str = ".") -> Path:
    workspace = Path(workspace_path).resolve()
    target = (workspace / relative_path).resolve()
    if not str(target).startswith(str(workspace)):
        raise ValueError("Path traversal detected")
    return target


@app.call_tool()
async def call_tool(name: str, arguments: dict) -> list[TextContent]:
    workspace_path = arguments.get("workspace_path", "")

    if name == "list_files":
        directory = arguments.get("directory", ".")
        target = _validate_path(workspace_path, directory)
        if not target.exists():
            return [TextContent(type="text", text=f"Directory not found: {directory}")]
        files = sorted(str(p.relative_to(target)) for p in target.rglob("*") if p.is_file())
        return [TextContent(type="text", text="\n".join(files[:500]))]

    elif name == "read_file":
        file_path = arguments["file_path"]
        target = _validate_path(workspace_path, file_path)
        if not target.exists():
            return [TextContent(type="text", text=f"File not found: {file_path}")]
        content = target.read_text(errors="replace")
        return [TextContent(type="text", text=content[:50000])]

    elif name == "search_code":
        pattern = arguments["pattern"]
        file_glob = arguments.get("file_glob", "")
        cmd = ["rg", "--json", "-m", "20", pattern]
        if file_glob:
            cmd.extend(["-g", file_glob])
        cmd.append(workspace_path)
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        return [TextContent(type="text", text=result.stdout[:10000])]

    elif name == "get_repository_structure":
        max_depth = arguments.get("max_depth", 3)
        target = _validate_path(workspace_path)
        lines = []
        for p in sorted(target.rglob("*")):
            rel = p.relative_to(target)
            depth = len(rel.parts)
            if depth > max_depth:
                continue
            skip_dirs = {".git", "node_modules", ".venv", "venv", "dist", "build", "__pycache__"}
            if any(part in skip_dirs for part in rel.parts):
                continue
            prefix = "  " * (depth - 1)
            name_str = rel.name + ("/" if p.is_dir() else "")
            lines.append(f"{prefix}{name_str}")
        return [TextContent(type="text", text="\n".join(lines[:500]))]

    elif name == "run_tests":
        test_command = arguments["test_command"]
        timeout = arguments.get("timeout", 120)
        result = subprocess.run(
            test_command,
            shell=True,
            cwd=workspace_path,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        output = json.dumps({
            "exit_code": result.returncode,
            "stdout": result.stdout[:10000],
            "stderr": result.stderr[:5000],
        })
        return [TextContent(type="text", text=output)]

    elif name == "git_diff":
        result = subprocess.run(
            ["git", "diff"], cwd=workspace_path, capture_output=True, text=True
        )
        return [TextContent(type="text", text=result.stdout[:20000])]

    elif name == "git_status":
        result = subprocess.run(
            ["git", "status", "--short"], cwd=workspace_path, capture_output=True, text=True
        )
        return [TextContent(type="text", text=result.stdout)]

    return [TextContent(type="text", text=f"Unknown tool: {name}")]


async def main():
    async with stdio_server() as (read_stream, write_stream):
        await app.run(read_stream, write_stream)


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
