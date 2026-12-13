import pytest

from tools.check_pr import TEMPLATE, problems


def review(body, files=(), base="develop", head="topic", repo=1):
    return problems(
        {
            "base": {"ref": base, "repo": {"id": 1}},
            "head": {"ref": head, "repo": {"id": repo}},
            "body": body,
        },
        set(files),
    )


@pytest.fixture
def complete():
    template = TEMPLATE.read_text().replace("[ ]", "[x]")
    for heading in ("Change", "Documentation", "Verification", "Risks and rollback"):
        template = template.replace(
            "## " + heading + "\n", "## " + heading + "\nReviewed fixture.\n"
        )
    return template


def test_pr_review(complete):
    assert not review(complete.replace("\n", "\r\n"))
    assert review(None)
    assert review(complete.replace("Reviewed fixture.", "TBD"))
    assert review(TEMPLATE.read_text().replace("[ ]", "[x]"))
    assert review(complete.replace("[x]", "[ ]", 1))
    assert review(complete, base="main")
    assert review(complete, base="main", head="develop", repo=2)
    assert not review(complete, base="main", head="develop")


def test_changed_paths(complete):
    assert review(complete, ["requirements-dev.txt"])
    assert not review(
        complete.replace("## Dependencies", "## Dependencies\nDev checks only."),
        ["pyproject.toml"],
    )
    assert len(review(complete, ["src/app.py"])) == 2
    assert not review(complete, ["src/app.py", "tests/test_app.py", "README.md"])
    explained = complete.replace(
        "## Verification",
        "## Verification\nTests unchanged because the existing test covers it.",
    ).replace(
        "## Documentation",
        "## Documentation\nDocs unchanged because behavior is identical.",
    )
    assert not review(explained, ["src/app.py"])
