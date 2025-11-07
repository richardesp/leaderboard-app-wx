import asyncio
from fastmcp import Client

# MCP server URL — update if needed
MCP_URL = input("Introduce the MCP server URL (appending /mcp): ")


async def main():
    # Initialize MCP client
    async with Client(MCP_URL) as client:
        print(f"✅ Connected to MCP server at {MCP_URL}\n")

        # -------------------------------------------------
        # List all available tools
        # -------------------------------------------------
        print("🧰 Available Tools:\n")
        tools = await client.list_tools()
        for tool in tools:
            print(f"- {tool.name}")
            if tool.description:
                print(f"  📘 {tool.description}")
            if tool.inputSchema:
                print(f"  🧩 Input Schema: {tool.inputSchema}")
            print()

        # -------------------------------------------------
        # List available resources
        # -------------------------------------------------
        print("\n📚 Available Resources:\n")
        resources = await client.list_resources()
        if resources:
            for res in resources:
                print(f"- {res.uri}")
                if res.description:
                    print(f"  📘 {res.description}")
                print()
        else:
            print("  (No resources exposed by this server)\n")

        # -------------------------------------------------
        # Optionally call a specific tool
        # -------------------------------------------------
        print("⚙️ Calling tool: upload_data\n")
        result = await client.call_tool(
            "upload_data", {"creator_user": "alice", "data": {"adios": "mundo"}}
        )
        print("Result:\n", result)

        print("⚙️ Calling tool: get_data\n")
        result = await client.call_tool("get_data", {})
        print("Result:\n", result)


if __name__ == "__main__":
    asyncio.run(main())
