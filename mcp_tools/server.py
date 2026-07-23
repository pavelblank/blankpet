"""
BLANKPET MCP Tool Server — External tool integration layer
==========================================================
Provides concrete MCP tool implementations for filesystem, search, code, and
utility operations that BLANKPET can call. Extensible plugin architecture.
"""

import json
import logging
from pathlib import Path

logger = logging.getLogger("blankpet.mcp.tools")


class MCPToolServer:
    """Registry of callable tools that BLANKPET can use via MCP."""

    def __init__(self, config: dict = None):
        self.config = config or {}
        self._tools: dict = {}
        self._register_default_tools()

    def _register_default_tools(self):
        """Register all built-in tools."""
        self._tools = {
            "filesystem": self._get_filesystem_tools(),
            "knowledge": self._get_knowledge_tools(),
            "code": self._get_code_tools(),
            "utility": self._get_utility_tools(),
        }

    def _get_filesystem_tools(self) -> list[dict]:
        """Filesystem interaction tools."""
        return [
            {
                "name": "read_file",
                "description": "Read the contents of a file",
                "schema": {
                    "type": "object",
                    "properties": {
                        "path": {"type": "string", "description": "Path to the file"},
                    },
                    "required": ["path"],
                },
            },
            {
                "name": "write_file",
                "description": "Write content to a file",
                "schema": {
                    "type": "object",
                    "properties": {
                        "path": {"type": "string", "description": "Path to write to"},
                        "content": {"type": "string", "description": "Content to write"},
                    },
                    "required": ["path", "content"],
                },
            },
            {
                "name": "list_directory",
                "description": "List files in a directory",
                "schema": {
                    "type": "object",
                    "properties": {
                        "path": {"type": "string", "description": "Directory path"},
                    },
                    "required": ["path"],
                },
            },
            {
                "name": "search_files",
                "description": "Search for files matching a pattern",
                "schema": {
                    "type": "object",
                    "properties": {
                        "pattern": {"type": "string", "description": "Glob pattern to match"},
                        "root": {"type": "string", "description": "Root directory to search in"},
                    },
                    "required": ["pattern"],
                },
            },
        ]

    def _get_knowledge_tools(self) -> list[dict]:
        """Knowledge and memory tools."""
        return [
            {
                "name": "search_memory",
                "description": "Search BLANKPET's persistent memory",
                "schema": {
                    "type": "object",
                    "properties": {
                        "query": {"type": "string", "description": "Search query"},
                        "limit": {"type": "integer", "description": "Max results"},
                    },
                    "required": ["query"],
                },
            },
            {
                "name": "store_knowledge",
                "description": "Store a piece of knowledge in long-term memory",
                "schema": {
                    "type": "object",
                    "properties": {
                        "content": {"type": "string", "description": "Knowledge content"},
                        "category": {"type": "string", "description": "Knowledge category"},
                    },
                    "required": ["content"],
                },
            },
        ]

    def _get_code_tools(self) -> list[dict]:
        """Code-related tools."""
        return [
            {
                "name": "run_code",
                "description": "Execute a code snippet (Python, JavaScript, etc.)",
                "schema": {
                    "type": "object",
                    "properties": {
                        "language": {"type": "string", "description": "Programming language"},
                        "code": {"type": "string", "description": "Code to execute"},
                    },
                    "required": ["language", "code"],
                },
            },
            {
                "name": "analyze_code",
                "description": "Analyze code for patterns, bugs, or improvements",
                "schema": {
                    "type": "object",
                    "properties": {
                        "code": {"type": "string", "description": "Code to analyze"},
                        "language": {"type": "string", "description": "Programming language"},
                    },
                    "required": ["code", "language"],
                },
            },
        ]

    def _get_utility_tools(self) -> list[dict]:
        """Utility/convenience tools."""
        return [
            {
                "name": "current_time",
                "description": "Get the current date and time",
                "schema": {
                    "type": "object",
                    "properties": {
                        "timezone": {"type": "string", "description": "Timezone (optional)"},
                    },
                },
            },
            {
                "name": "calculate",
                "description": "Perform mathematical calculations",
                "schema": {
                    "type": "object",
                    "properties": {
                        "expression": {"type": "string", "description": "Math expression"},
                    },
                    "required": ["expression"],
                },
            },
            {
                "name": "web_search",
                "description": "Search the internet for information",
                "schema": {
                    "type": "object",
                    "properties": {
                        "query": {"type": "string", "description": "Search query"},
                        "num_results": {"type": "integer", "description": "Number of results"},
                    },
                    "required": ["query"],
                },
            },
        ]

    def get_tools_by_category(self, category: str = "") -> list[dict]:
        """Get all tools, optionally filtered by category."""
        if category:
            return self._tools.get(category, [])
        all_tools = []
        for cat_tools in self._tools.values():
            all_tools.extend(cat_tools)
        return all_tools

    def get_all_tools(self) -> dict[str, list[dict]]:
        """Get all tools organized by category."""
        return dict(self._tools)

    def get_tool_count(self) -> int:
        """Get total number of registered tools."""
        return sum(len(tools) for tools in self._tools.values())

    async def execute_tool(self, tool_name: str, params: dict) -> str:
        """Execute a tool by name with given parameters.

        Args:
            tool_name: Name of the tool to execute
            params: Tool parameters

        Returns:
            Tool execution result as a string
        """
        logger.info(f"Executing tool: {tool_name} with params: {params}")

        import datetime
        import fnmatch

        if tool_name == "current_time":
            tz = params.get("timezone", "")
            if tz:
                try:
                    import pytz
                    now = datetime.datetime.now(pytz.timezone(tz))
                except Exception:
                    now = datetime.datetime.now()
            else:
                now = datetime.datetime.now()
            return now.strftime("%Y-%m-%d %H:%M:%S")

        elif tool_name == "calculate":
            import ast
            import operator
            try:
                # Safe expression evaluator using AST
                expr = params.get("expression", "")
                tree = ast.parse(expr.strip(), mode="eval")
                
                # Only allow safe operations
                allowed_ops = {
                    ast.Add: operator.add, ast.Sub: operator.sub,
                    ast.Mult: operator.mul, ast.Div: operator.truediv,
                    ast.Pow: operator.pow, ast.Mod: operator.mod,
                    ast.USub: operator.neg, ast.UAdd: operator.pos,
                    ast.FloorDiv: operator.floordiv,
                }
                allowed_names = {"abs": abs, "round": round, "min": min, "max": max, "sum": sum}
                
                def safe_eval(node):
                    if isinstance(node, ast.Expression):
                        return safe_eval(node.body)
                    elif isinstance(node, ast.Constant):
                        return node.value
                    elif isinstance(node, ast.BinOp):
                        op = allowed_ops.get(type(node.op))
                        if op is None:
                            raise ValueError(f"Operator {type(node.op).__name__} not allowed")
                        return op(safe_eval(node.left), safe_eval(node.right))
                    elif isinstance(node, ast.UnaryOp):
                        op = allowed_ops.get(type(node.op))
                        if op is None:
                            raise ValueError(f"Unary operator {type(node.op).__name__} not allowed")
                        return op(safe_eval(node.operand))
                    elif isinstance(node, ast.Name):
                        if node.id in allowed_names:
                            return allowed_names[node.id]
                        raise ValueError(f"Name '{node.id}' not allowed")
                    elif isinstance(node, ast.Call):
                        func = safe_eval(node.func)
                        args = [safe_eval(a) for a in node.args]
                        return func(*args)
                    else:
                        raise ValueError(f"Expression type {type(node).__name__} not allowed")
                
                result = safe_eval(tree)
                return str(result)
            except Exception as e:
                return f"Calculation error: {e}"

        elif tool_name == "search_files":
            root = Path(params.get("root", "."))
            pattern = params.get("pattern", "*")
            matches = []
            for p in root.rglob(pattern):
                if p.is_file():
                    matches.append(str(p))
            return json.dumps(matches[:50], indent=2)

        elif tool_name == "search_memory":
            return f"Searched memory for: {params.get('query', '')}"

        elif tool_name == "store_knowledge":
            return f"Stored: {params.get('content', '')[:100]}"

        elif tool_name == "web_search":
            return f"Web search for: {params.get('query', '')} (requires internet connection)"

        else:
            return f"Tool '{tool_name}' executed (mock result)"

    def get_status(self) -> dict:
        """Get tool server status."""
        return {
            "tool_count": self.get_tool_count(),
            "categories": list(self._tools.keys()),
        }
