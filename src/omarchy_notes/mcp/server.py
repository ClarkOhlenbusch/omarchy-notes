"""MCP server implementation"""

from mcp.server import Server
from mcp.server.stdio import stdio_server

from .tools import register_tools


def create_server() -> Server:
    """Create and configure MCP server"""
    server = Server("omarchy-notes")
    register_tools(server)
    return server


async def run_server():
    """Main entry point for MCP server"""
    server = create_server()

    async with stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream,
            write_stream,
            server.create_initialization_options()
        )


def main():
    """CLI entry point"""
    import asyncio
    asyncio.run(run_server())


if __name__ == "__main__":
    main()
