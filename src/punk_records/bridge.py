"""Owner-side conversation endpoint. One local connection, no network bind."""

import os
import socket
import sys
import time
from collections.abc import Callable, Iterator
from contextlib import closing
from pathlib import Path

from pydantic import TypeAdapter

from .memory import Memory, propose, review_private
from .model import Name, check, loads
from .query import encode
from .recall import PickerFull, Recall, Review, Session
from .vault import Conflict, Denied, Vault, private, safe, separate

LIMIT = 16384
UNAVAILABLE = {"status": "unavailable"}


def dispatch(session: Session, raw: bytes) -> dict:
    request = loads(raw)
    check(type(request) is dict and set(request) == {"name", "arguments"})
    args = request["arguments"]
    if request["name"] == "punk_recall":
        try:
            return session.recall(Recall.model_validate(args))
        except PickerFull:
            print(
                "Too many matches for a complete list. Use owner history to find "
                "the record, then review a manual context release by #record-uuid.",
                file=sys.stderr,
            )
            return UNAVAILABLE
    if request["name"] == "punk_propose":
        return propose(session, Memory.model_validate(args))
    raise Denied


Wait = Callable[[socket.socket, float], None]


def requests(conn: socket.socket, wait: Wait | None) -> Iterator[bytes]:
    """Keep the same deadline across fragments and retain pipelined requests."""
    pending = b""
    for _ in range(64):
        deadline = time.monotonic() + 120
        while b"\n" not in pending:
            if len(pending) >= LIMIT:
                return
            if wait:
                wait(conn, deadline)
            left = deadline - time.monotonic()
            if left <= 0:
                return
            conn.settimeout(left)
            data = conn.recv(LIMIT - len(pending))
            if not data:
                return
            pending += data
        line, _, pending = pending.partition(b"\n")
        conn.settimeout(120)
        yield line


def serve(
    v: Vault,
    endpoint: Path,
    destination: str,
    review: Review,
    *,
    wait: Wait | None = None,
    review_access: bool = False,
) -> None:
    """Owner calls this from a private terminal with a restrictive umask."""
    endpoint = safe(endpoint)
    private(endpoint.parent)
    separate(*v.locations, endpoint)
    TypeAdapter(Name).validate_python(destination)
    check(destination != "obsidian")
    v.require_review()
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as listener:
            listener.bind(os.fspath(endpoint))
            try:
                endpoint.chmod(0o600)
                if review_access and not review_private(v, destination, review):
                    return
                listener.listen(1)
                listener.settimeout(120)
                if wait:
                    wait(listener, time.monotonic() + 120)
                conn, _ = listener.accept()
            finally:
                endpoint.unlink(missing_ok=True)
        with conn, closing(Session(v, destination, review)) as session:
            for line in requests(conn, wait):
                try:
                    result = dispatch(session, line)
                except (ValueError, Denied):
                    result = UNAVAILABLE
                except Conflict:
                    conn.sendall(encode(UNAVAILABLE) + b"\n")
                    return
                conn.sendall(encode(result) + b"\n")
    except TimeoutError:
        return
