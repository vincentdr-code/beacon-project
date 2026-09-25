import pytest
from pydantic import ValidationError

from app.schemas import ResponseIn
from app.security import frame_ancestors, hash_ip, strip_query

BASE = {"survey": "acme-main", "score": 9, "respondentId": "abcdef12"}


def make(**overrides):
    return ResponseIn.model_validate({**BASE, **overrides})


def test_minimal_payload_defaults():
    r = make()
    assert r.intent == "general"
    assert r.comment is None


@pytest.mark.parametrize("score", ["9", 11, -1, 9.5, True])
def test_bad_scores_rejected(score):
    with pytest.raises(ValidationError):
        make(score=score)


@pytest.mark.parametrize("intent", ["Signup", "has space", "", "x" * 65, "a;b"])
def test_bad_intents_rejected(intent):
    with pytest.raises(ValidationError):
        make(intent=intent)


def test_comment_is_trimmed_and_blank_becomes_none():
    assert make(comment="  great  ").comment == "great"
    assert make(comment="   ").comment is None


def test_long_comment_rejected():
    with pytest.raises(ValidationError):
        make(comment="x" * 1001)


def test_oversized_metadata_rejected():
    with pytest.raises(ValidationError):
        make(metadata={"k": "x" * 3000})


def test_bad_respondent_id_rejected():
    with pytest.raises(ValidationError):
        make(respondentId="short")


def test_customer_id_is_ignored():
    r = make(customerId="someone-else")
    assert not hasattr(r, "customerId") and "customer_id" not in r.model_dump()


def test_strip_query():
    assert strip_query("https://a.example/p?q=1#x") == "https://a.example/p"
    assert strip_query("javascript:alert(1)") is None
    assert strip_query(None) is None
    assert strip_query("") is None


def test_hash_ip_is_salted_and_stable():
    assert hash_ip("1.2.3.4", "s") == hash_ip("1.2.3.4", "s")
    assert hash_ip("1.2.3.4", "s") != hash_ip("1.2.3.4", "t")
    assert len(hash_ip("1.2.3.4", "s")) == 64


def test_frame_ancestors_always_allows_self():
    # 'self' lets the admin demo console frame a host site that frames the widget:
    # browsers check every ancestor in the chain, including the NPS origin at the top.
    assert frame_ancestors([]) == "'self'"
    assert frame_ancestors(["https://a.example", "https://b.example:8443"]) == (
        "'self' https://a.example https://b.example:8443"
    )
    assert frame_ancestors(["https://a.example; script-src *", "nope", "*"]) == "'self'"
