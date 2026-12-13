"""Offline synthetic MCP round trip, run with the bridge extra installed."""

import asyncio
import os
import sys
import tempfile
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from punk_records.bridge import UNAVAILABLE, serve
from punk_records.fixture import at, sample
from punk_records.vault import Vault


async def exercise(endpoint: Path) -> None:
    adapter = Path(sys.executable).with_name("punk-records-bridge")
    transport = StdioServerParameters(command=str(adapter), args=[str(endpoint)])
    async with stdio_client(transport) as streams, ClientSession(*streams) as client:
        await client.initialize()
        tools = await client.list_tools()
        assert {t.name for t in tools.tools} == {"punk_recall", "punk_propose"}

        async def call(name, **args):
            reply = await client.call_tool(name, args)
            assert "Mira" not in str(reply) and "Confidential" not in str(reply)
            assert not reply.isError
            return reply.structuredContent

        scope = {"subject": "Blue", "predicate": "meeting_day"}
        question = dict(scope, question="When do we meet?")
        assert await call("punk_recall", **question, destination="other") == UNAVAILABLE
        assert (
            await call(
                "punk_recall", subject="Blue", predicate="reason", question="Why?"
            )
            == UNAVAILABLE
        )
        past = await call(
            "punk_recall", **question, effective=at("06-02"), known=at("06-02")
        )
        assert past["evidence"][0]["text"] == "Tuesday"
        first = await call("punk_recall", **question)
        assert first["evidence"][0]["text"] == "Thursday"
        assert first == await call("punk_recall", **question)
        edit = dict(scope, text="Friday", replaces=first["evidence"][0]["cite"])
        assert await call("punk_propose", **edit, approved=True) == UNAVAILABLE
        assert await call("punk_propose", **edit) == UNAVAILABLE
        assert await call("punk_propose", **edit) == {
            "status": "accepted_locally",
            "sharing": "private",
        }
        assert await call("punk_recall", **question) == UNAVAILABLE


async def main():
    os.umask(0o077)
    with tempfile.TemporaryDirectory() as base:
        root = Path(base).resolve()
        v = Vault.create(root / "data", root / "owner")
        v.append(sample(), v.head)
        endpoint = root / "pipe"
        answers = iter(["once", "repeat", "cancel", "save"])
        prompts = []

        def scripted_review(prompt):
            prompts.append(prompt)
            return next(answers)

        task = asyncio.create_task(
            asyncio.to_thread(serve, v, endpoint, "assistant-demo", scripted_review)
        )
        for _ in range(200):
            if task.done():
                await task
            if endpoint.exists():
                break
            await asyncio.sleep(0.01)
        await exercise(endpoint)
        await task
        assert len(prompts) == 4 and not endpoint.exists()
        restored = Vault(v.path, v.state).open()
        assert any(
            r.value == "Friday" and r.assertion == "import"
            for r in restored.rows.values()
        )
        print(
            "MCP round trip passed. Two release reviews, one repeat, one cancellation, one private correction."
        )


if __name__ == "__main__":
    asyncio.run(main())
