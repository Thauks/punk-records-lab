"""Read PR metadata as data. Never pass the PR description to the shell."""

import json
import os
import re
import subprocess
from pathlib import Path

TEMPLATE = Path(".github/pull_request_template.md")


def problems(pr: dict, files: set[str]) -> list[str]:
    errors = []
    base, head = pr["base"], pr["head"]
    if base["ref"] == "main":
        if (
            head["ref"] != "develop"
            or (head.get("repo") or {}).get("id") != base["repo"]["id"]
        ):
            errors.append("Promote main only from this repository's develop branch.")
    elif base["ref"] != "develop":
        errors.append("Target develop for topic PRs.")

    body = re.sub(r"<!--.*?-->", "", pr["body"] or "", flags=re.DOTALL).replace(
        "\r", ""
    )
    sections = {}
    for block in re.split(r"(?m)^## ", body)[1:]:
        title, _, text = block.partition("\n")
        sections[title.strip()] = text.strip()
    required = ["Change", "Verification", "Documentation", "Risks and rollback"]
    if any(f == "pyproject.toml" or f.startswith("requirements") for f in files):
        required.append("Dependencies")
    for title in required:
        if sections.get(title, "").casefold() in {"", "...", "…", "tbd", "n/a"}:
            errors.append(f"Fill in the {title} section.")
    expected = re.findall(r"(?m)^- \[ \] (.+)$", TEMPLATE.read_text())
    checked = re.findall(r"(?m)^- \[[xX]\] (.+)$", sections.get("Review", ""))
    if not expected or not set(expected).issubset(checked):
        errors.append("Complete the review checklist from the PR template.")
    if any(f.startswith("src/") for f in files):
        if (
            not any(f.startswith("tests/") for f in files)
            and "tests unchanged because "
            not in sections.get("Verification", "").lower()
        ):
            errors.append(
                "Add regression tests or explain 'Tests unchanged because ...'."
            )
        if (
            not any(f.endswith(".md") for f in files)
            and "docs unchanged because "
            not in sections.get("Documentation", "").lower()
        ):
            errors.append("Update the guides or explain 'Docs unchanged because ...'.")
    return errors


def main() -> None:
    pr = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text())["pull_request"]
    commits = [pr[side]["sha"] for side in ("base", "head")]
    if not all(re.fullmatch("[0-9a-f]{40}", s) for s in commits):
        raise SystemExit("Invalid Git revision.")
    diff = ["git", "diff", "--no-ext-diff", "...".join(commits)]
    if subprocess.run(
        [*diff, "--check"], check=False, stdout=subprocess.DEVNULL
    ).returncode:
        raise SystemExit(
            "Fix whitespace errors or conflict markers. Run git diff --check locally."
        )
    files = set(
        subprocess.check_output([*diff, "--name-only", "--no-renames", "-z"])
        .decode()
        .split("\0")
    )
    errors = problems(pr, files)
    if errors:
        raise SystemExit("\n".join(errors))


if __name__ == "__main__":
    main()
