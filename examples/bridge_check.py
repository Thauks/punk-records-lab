"""Offline synthetic MCP round trip, run with the bridge extra installed."""

import asyncio
import json
import os
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from punk_records.bridge import UNAVAILABLE, serve
from punk_records.fixture import at, sample
from punk_records.query import encode
from punk_records.vault import Vault


async def exercise(endpoint: Path, *, resume: bool = False) -> None:
    config = json.loads((endpoint.parent / "mcp.json").read_text())
    transport = StdioServerParameters(**config["mcpServers"]["punk-records"])
    async with stdio_client(transport) as streams, ClientSession(*streams) as client:
        await client.initialize()
        tools = await client.list_tools()
        assert {t.name for t in tools.tools} == {"punk_recall", "punk_propose"}

        async def call(name, **args):
            reply = await client.call_tool(name, args)
            assert "Mira" not in str(reply) and "Confidential" not in str(reply)
            assert not reply.isError
            assert len(reply.content) == 1
            assert reply.content[0].text == encode(reply.structuredContent).decode()
            return reply.structuredContent

        atlas = {"subject": "Atlas", "predicate": "project_status"}
        if resume:
            corrected = await call(
                "punk_recall",
                subject="Blue",
                predicate="meeting_day",
                question="When do we meet?",
            )
            assert corrected["evidence"][0]["text"] == "Friday"
            answer = await call(
                "punk_recall", **atlas, question="Where did Atlas leave off?"
            )
            assert answer["evidence"][0]["text"] == "Review the headings"
            return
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
            "punk_recall",
            subject="Blue",
            question="Which day is our weekly sync?",
            max_bytes=256,
            effective=at("06-02"),
            known=at("06-02"),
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

        assert await call("punk_propose", **atlas, text="Review the headings") == {
            "status": "accepted_locally",
            "sharing": "eligible_for_review",
        }


async def session(
    v: Vault, endpoint: Path, decisions: list[str], *, resume: bool = False
):
    answers = iter(decisions)
    prompts = []

    def scripted_review(prompt):
        prompts.append(prompt)
        return next(answers)

    ready = threading.Event()
    task = asyncio.create_task(
        asyncio.to_thread(
            serve,
            v,
            endpoint,
            "assistant-demo",
            scripted_review,
            review_access=resume,
            wait=lambda *_: ready.set(),
        )
    )
    for _ in range(200):
        if task.done():
            await task
        if ready.is_set():
            break
        await asyncio.sleep(0.01)
    assert ready.is_set()
    await exercise(endpoint, resume=resume)
    await task
    assert len(prompts) == len(decisions) and not endpoint.exists()


def prepare(root: Path) -> Path:
    folder = root / "link"
    endpoint = folder / "records.sock"
    adapter = Path(sys.executable).with_name("punk-records-bridge")
    command = [adapter, "--prepare", folder]
    result = subprocess.run(command, capture_output=True, check=True)
    assert not result.stdout and folder.stat().st_mode & 0o077 == 0
    server = {"command": str(adapter), "args": [str(endpoint)]}
    assert json.loads((folder / "mcp.json").read_text()) == {
        "mcpServers": {"punk-records": server}
    }
    source = Path(__file__).resolve().parents[1] / "skills/punk-records/SKILL.md"
    assert (folder / "punk-records/SKILL.md").read_bytes() == source.read_bytes()
    assert subprocess.run(command, capture_output=True, check=False).returncode != 0
    return endpoint


async def main():
    os.umask(0o077)
    with tempfile.TemporaryDirectory() as base:
        root = Path(base).resolve()
        v = Vault.create(root / "data", root / "owner")
        v.append(sample(), v.head)
        endpoint = prepare(root)
        await session(
            v, endpoint, ["once", "repeat", "cancel", "save", "save-review", "allow"]
        )
        restored = Vault(v.path, v.state).open()
        assert any(
            r.value == "Friday" and r.assertion == "import"
            for r in restored.rows.values()
        )
        before = restored.head
        serve(restored, endpoint, "assistant-demo", lambda _: "", review_access=True)
        assert restored.head == before and not endpoint.exists()
        await session(restored, endpoint, ["allow", "once", "once"], resume=True)
        print(
            "MCP passed. Private correction, startup access review and two approved recalls in a fresh session."
        )


if __name__ == "__main__":
    asyncio.run(main())
