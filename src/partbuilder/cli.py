"""CLI entry point for PartBuilder."""

import asyncio


def main():
    """Run the PartBuilder MCP server."""
    from partbuilder.server import main as server_main
    asyncio.run(server_main())


if __name__ == "__main__":
    main()
