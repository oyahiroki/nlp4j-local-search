"""MCP サーバーの生成と全ツール登録。"""
from __future__ import annotations

from importlib.metadata import version, PackageNotFoundError

from mcp.server.mcpserver import MCPServer as FastMCP

from .tools.aggregate import register_aggregate_tools
from .tools.crud import register_crud_tools
from .tools.schema import register_schema_tools
from .tools.search import register_search_tools
from .tools.system import register_system_tools


def _get_version() -> str:
    try:
        return version("nlp4j-local-search")
    except PackageNotFoundError:
        return "0.0.0"


def create_mcp_server() -> FastMCP:
    """全ツールを登録した FastMCP インスタンスを生成して返す。"""
    mcp = FastMCP("nlp4j-local-search", version=_get_version())

    register_search_tools(mcp)
    register_crud_tools(mcp)
    register_aggregate_tools(mcp)
    register_schema_tools(mcp)
    register_system_tools(mcp)

    return mcp
