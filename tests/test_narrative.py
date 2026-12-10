from types import SimpleNamespace

import pytest
from google.genai import errors
from equity_scan import narrative

from equity_scan.narrative import build_prompt, write_narrative
from equity_scan.universe import Stock

S = Stock("MSFT", "Microsoft", "Information Technology")


def client(fn):
    return SimpleNamespace(models=SimpleNamespace(generate_content=fn))


def test_prompt_contains_source_material():
    p = build_prompt(S, "Makes software.", ["Cloud revenue jumps"])
    assert all(x in p for x in ["Microsoft", "MSFT", "Makes software.", "Cloud revenue jumps"])


def test_story_is_capped_at_two_paragraphs():
    reply = SimpleNamespace(text='{"description": "d", "story": ["a", "b", "c"]}')
    assert write_narrative(client(lambda **k: reply), S, "", []).story == ["a", "b"]


def test_failure_returns_none():
    def boom(**k):
        raise RuntimeError("quota")

    assert write_narrative(client(boom), S, "", []) is None


def api_error(code):
    def fail(**k):
        raise errors.APIError(code, {"error": {"message": "x"}})

    return fail


def test_rate_limit_that_outlasts_the_retries_is_reported_as_exhausted(monkeypatch):
    monkeypatch.setattr(narrative.time, "sleep", lambda s: None)
    with pytest.raises(narrative.QuotaExhausted):
        write_narrative(client(api_error(429)), S, "", [])


def test_other_api_errors_return_none():
    assert write_narrative(client(api_error(400)), S, "", []) is None
