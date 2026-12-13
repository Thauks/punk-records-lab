import json
from pathlib import Path

import pytest

from punk_records.fixture import at, fact, ident, sample
from punk_records.model import Record, resolve, validate


def test_schema():
    assert (
        json.loads(Path("schemas/record.json").read_text())
        == Record.model_json_schema()
    )
    for row in sample() + [fact(55, "🌳\nÉté", kind="note")]:
        assert Record.parse(row.model_dump_json()) == row


@pytest.mark.parametrize(
    "extra", ['"id":1', '"schema_version":2', '"unknown":0', '"value":NaN']
)
def test_invalid(extra):
    with pytest.raises(ValueError):
        Record.parse("{" + extra + "," + sample()[2].model_dump_json()[1:])


def test_links():
    for change in [
        {"subject": ident(88)},
        {"source_id": ident(77)},
        {"supersedes": ident(2)},
        {"predicate": "other"},
    ]:
        rows = sample()
        rows[3] = rows[3].model_copy(update=change)
        with pytest.raises((KeyError, ValueError)):
            validate(rows)


def test_time():
    rows = sample()
    key = ident(90), "meeting_day"

    def answer(e, k):
        return resolve(validate(rows), e, k).get(key, [])

    june = at("06-02")
    times = [
        (june, june),
        (june, at()),
        (at("05-31", "23:59"), at()),
        (at("06-01", "00:00"), at("06-04", "09:00")),
        (at(), at()),
        (june, at("06-04", "08:59")),
    ]
    assert [answer(*t)[0].value for t in times] == json.loads(
        Path("examples/synthetic-vault/expected.json").read_text()
    )
    rows.append(fact(30, "Friday", valid_until=at()))
    assert len(answer(june, at())) == 2 and len(answer(at(), at())) == 1
    rows.append(
        fact(31, None, supersedes=ident(2), status="withdrawn", recorded_at=at())
    )
    assert not answer(at(), at())


@pytest.mark.parametrize(
    "fields",
    [
        {"schema_version": 2},
        {"recorded_at": "2026-06-06"},
        {"valid_until": at("04-01")},
        {"source_id": None},
        {"value": "a" * 196609},
        {"value": "AGE-SECRET-KEY-FAKE"},
        {"assertion": "model"},
        {"grants": [{"destination": "test"}]},
        {"kind": "invalid"},
    ],
)
def test_reject_record(fields):
    obj = sample()[2].model_dump(mode="json")
    with pytest.raises(ValueError):
        Record.parse(json.dumps(obj | fields))


@pytest.mark.parametrize(
    "capture,recorded", [("06-05", "06-05"), ("06-01", "06-05"), ("06-05", "06-01")]
)
def test_future_source(capture, recorded):
    source = sample()[0].model_copy(
        update={"captured_at": at(capture), "recorded_at": at(recorded)}
    )
    claim = fact(75, "Friday", recorded_at=at("06-02"))
    with pytest.raises(ValueError):
        validate([source, claim])


def test_contemporaneous_retroactive_source():
    source = sample()[0].model_copy(update={"captured_at": at(), "recorded_at": at()})
    claim = fact(75, "Friday", recorded_at=at())
    rows = validate([source, claim])
    assert not resolve(rows, at("06-01"), at("06-02"))
    assert resolve(rows, at("06-01"), at())


def test_persisted_schema_contract():
    import fastjsonschema

    validate_json = fastjsonschema.compile(
        json.loads(Path("schemas/record.json").read_text()), use_default=False
    )
    record = fact(70, "東京\nCafé", kind="note").model_dump(mode="json")
    record.pop("id")
    record.pop("schema_version")
    created = Record.model_validate_json(json.dumps(record))
    data = created.model_dump(mode="json")
    assert validate_json(data) == data
    for invalid in ("extra" + data["recorded_at"], data["recorded_at"] + "extra"):
        with pytest.raises(fastjsonschema.JsonSchemaException):
            validate_json(data | {"recorded_at": invalid})
    assert Record.parse(json.dumps(data)) == created
    for obj in [
        {k: v for k, v in data.items() if k != missing}
        for missing in ("id", "schema_version")
    ] + [data | {"recorded_at": "2026-05-01T08:00:00"}]:
        with pytest.raises(fastjsonschema.JsonSchemaException):
            validate_json(obj)
        with pytest.raises(ValueError):
            Record.parse(json.dumps(obj))
