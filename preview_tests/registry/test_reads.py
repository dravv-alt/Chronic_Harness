import pytest
from chronic_preview.demo import demo_reader, demo_request
from chronic_preview.registry import Dispatcher, TOOLS, Result
from chronic_preview.contracts import Session

args = dict(schema_version="1", idempotency_key="a")
field = dict(args, field="blood_pressure")
name = "memory_get_visit_field"


@pytest.fixture
def dispatcher():
    r = demo_reader()
    yield Dispatcher(r, demo_request())
    r.gateway.close()


@pytest.mark.parametrize("tool", TOOLS)
def test_reads(dispatcher, tool):
    assert set(dispatcher.discover()) == set(TOOLS)
    out = dispatcher.call(tool, field if tool.startswith("memory") else args)
    assert Result.model_validate_json(out.model_dump_json()) == out
    assert out.status == "SUPPORTED"
    assert "79 bpm" not in str(out) and "16:30" not in str(out)
    if tool == "memory_get_evidence":
        assert out.records[0].quote == "BP: 118/76 mmHg"
    if tool.startswith("consultation"):
        assert len(out.questions) == 3
    if tool == "health_get_coverage":
        assert out.coverage == (1, 4) and not out.records


@pytest.mark.parametrize("bad", [dict(actor="clinician"), dict(visit="v2"),
    dict(field="note"), dict(schema_version="2"), dict(idempotency_key="x"*65)])
def test_injection(dispatcher, bad):
    assert dispatcher.call(name, field | bad).status == "INVALID"
    assert dispatcher.call("sql", args).error == "UNKNOWN_TOOL"


def test_replay(dispatcher):
    result = dispatcher.call(name, field)
    assert dispatcher.call(name, field) == result
    assert dispatcher.call(name, dict(field, field="pulse")).error == "CHANGED_PAYLOAD"
    dispatcher.reader.current = lambda: Session("owner", "patient", frozenset())
    assert not dispatcher.discover()
    assert dispatcher.call(name, field).status == "RESTRICTED"


def test_limits(dispatcher):
    dispatcher.max_bytes = 100
    assert dispatcher.call(name, field).error == "OVERSIZE"
    assert "118/76" not in str(dispatcher.keys)
