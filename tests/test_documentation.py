"""Exercise the published examples without ever executing Markdown as code."""

import re
import shlex
import subprocess
from pathlib import Path
from urllib.parse import unquote

from punk_records.cli import parser
from punk_records.demo import demo
from punk_records.memory import Memory
from punk_records.model import loads
from punk_records.recall import Recall

ROOT = Path.cwd().resolve()
HUMAN = Path("README.md")
AI = Path("README.ai.md")
EXAMPLE = Path("examples/synthetic-vault/README.md")
SKILL = Path("skills/punk-records/SKILL.md")


def blocks(path, kind):
    return re.findall(
        rf"^```{kind}\n(.*?)^```$", path.read_text(), re.MULTILINE | re.DOTALL
    )


def test_local_markdown_links_and_fenced_examples():
    tracked = subprocess.check_output(["git", "ls-files", "-z"]).decode().split("\0")
    pages = {Path(f) for f in tracked if f.endswith(".md")}
    assert {HUMAN, AI, SKILL, EXAMPLE} <= pages
    for page in sorted(pages):
        text = page.read_text()
        for link in re.findall(
            r"\]\(([^)\n]+)\)", re.sub(r"```.*?```", "", text, flags=re.DOTALL)
        ):
            if "://" in link or link.startswith("mailto:"):
                continue
            name, _, anchor = unquote(link).partition("#")
            target = (page.parent / name if name else page).resolve().relative_to(ROOT)
            assert str(target) in tracked and target.is_file(), (page, link)
            if anchor:
                headings = re.findall(r"^#+ (.+)$", target.read_text(), re.MULTILINE)
                assert anchor in {
                    re.sub(r"[^\w -]", "", h.lower()).replace(" ", "-")
                    for h in headings
                }, (page, link)
        for block in blocks(page, "json"):
            loads(block)
        for block in blocks(page, "sh"):
            for line in block.splitlines():
                if line.startswith(("punk-records ", "records ")):
                    parser().parse_args(shlex.split(line)[1:])


def test_shared_packet_and_tool_fields():
    (packet,) = blocks(HUMAN, "json")
    (other,) = blocks(AI, "json")
    assert loads(packet) == loads(other)
    (entry,) = loads(packet)["evidence"]
    assert set(entry) == {"text", "cite"} and entry["text"] == "Thursday"
    assert f"[{entry['cite']}]" in AI.read_text()
    for tool, model in (("punk_recall", Recall), ("punk_propose", Memory)):
        for guide in (AI, SKILL):
            assert f"`{tool}`" in guide.read_text()
        for field in model.model_fields:
            assert f"`{field}`" in AI.read_text(), field


def test_published_demo(capsys):
    demo()
    output = re.sub(
        r'"cite":"[^"]+"', '"cite":"<opaque alias>"', capsys.readouterr().out
    )
    for guide in (HUMAN, EXAMPLE):
        (example,) = blocks(guide, "text")
        lines = iter(output.splitlines())
        for line in example.splitlines():
            assert line in lines, guide
