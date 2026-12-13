import pytest

from punk_records.bridge import dispatch
from punk_records.vault import Denied


@pytest.mark.privacy
@pytest.mark.parametrize(
    "raw",
    [
        b'{"name":"punk_recall","arguments":{"predicate":"reason","destination":"other"}}',
        b'{"name":"punk_propose","arguments":{"approved":true}}',
        b'{"name":"policy","arguments":{}}',
        b'{"name":"punk_recall","name":"punk_propose","arguments":{}}',
        b'{"name":"punk_propose","arguments":{},"owner":"private"}',
        b"{}",
    ],
)
def test_malformed_calls_do_not_reach_owner(raw):
    class NoActions:
        def recall(self, request):
            pytest.fail("unexpected request")

    with pytest.raises((ValueError, Denied)):
        dispatch(NoActions(), raw)


def test_bounded_requests():
    from unittest.mock import Mock

    from punk_records.bridge import LIMIT, requests

    conn = Mock()
    conn.recv.side_effect = [b"fir", b"st\nsecond\n", b"unfinished", b""]
    deadlines = []
    assert list(requests(conn, lambda _, t: deadlines.append(t))) == [
        b"first",
        b"second",
    ]
    assert deadlines[0] == deadlines[1]
    conn.recv.side_effect = [b"x" * LIMIT]
    assert not list(requests(conn, None))
    conn.recv.side_effect = [b"x\n" * 65]
    assert len(list(requests(conn, None))) == 64

    def cancel(*_):
        raise TimeoutError

    with pytest.raises(TimeoutError):
        list(requests(conn, cancel))
