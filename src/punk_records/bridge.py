"""Owner-side conversation endpoint. One local connection, no network bind."""

import os
import socket
import sys
from pathlib import Path

from pydantic import TypeAdapter

from .memory import Memory, propose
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


def serve(v: Vault, endpoint: Path, destination: str, review: Review) -> None:
    """Owner calls this from a private terminal with a restrictive umask."""
    endpoint = safe(endpoint)
    private(endpoint.parent)
    separate(*v.locations, endpoint)
    TypeAdapter(Name).validate_python(destination)
    session = Session(v, destination, review)
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as listener:
            listener.bind(os.fspath(endpoint))
            try:
                endpoint.chmod(0o600)
                listener.listen(1)
                listener.settimeout(120)
                conn, _ = listener.accept()
            finally:
                endpoint.unlink(missing_ok=True)
        with conn, conn.makefile("rb") as stream:
            conn.settimeout(120)
            for _ in range(64):
                line = stream.readline(LIMIT + 1)
                if not line or not line.endswith(b"\n") or len(line) > LIMIT:
                    return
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
    finally:
        session.close()
