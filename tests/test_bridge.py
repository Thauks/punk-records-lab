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
