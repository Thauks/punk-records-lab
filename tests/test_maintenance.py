"""Small offline checks for the public lab. Never read suspected secret files."""

import ast
import json
import re
import subprocess
from pathlib import Path


def test_no_private_artifacts():
    paths = subprocess.check_output(["git", "ls-files", "-z"]).decode().split("\0")
    forbidden = re.compile(
        r"^(?:\.env(?:\..*)?|identity|sign|id_rsa|id_ed25519|.*\.(?:age|bundle|pem|key|p12|pfx))$",
        re.IGNORECASE,
    )
    count = sum(bool(forbidden.fullmatch(Path(f).name)) for f in paths)
    assert count == 0, (
        f"{count} possible private artifacts tracked. Inspect filenames locally."
    )


def test_complexity_limits():
    # Only the two existing functions above Ruff's default get a ceiling.
    ceilings = {("cli.py", "run_action"): 29, ("model.py", "validate"): 11}
    report = subprocess.check_output(
        [
            "ruff",
            "check",
            "src",
            "--isolated",
            "--ignore-noqa",
            "--select",
            "C901",
            "--exit-zero",
            "--output-format",
            "json",
        ]
    )
    for item in json.loads(report):
        name, score = re.search(r"`([^`]+)`.*\((\d+) >", item["message"]).groups()
        target = (Path(item["filename"]).name, name)
        assert int(score) <= ceilings.get(target, 10), item["message"]


def test_no_duplicate_function_bodies():
    seen = {}
    for path in sorted(Path("src").rglob("*.py")):
        for fn in ast.walk(ast.parse(path.read_text())):
            if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            body = fn.body[1:] if ast.get_docstring(fn) else fn.body
            tree = ast.Module(body=body, type_ignores=[])
            if sum(isinstance(node, ast.stmt) for node in ast.walk(tree)) < 10:
                continue
            key = ast.dump(tree)
            origin = f"{path}:{fn.lineno}"
            assert key not in seen, (
                f"Duplicate function bodies at {origin} and {seen[key]}"
            )
            seen[key] = origin
