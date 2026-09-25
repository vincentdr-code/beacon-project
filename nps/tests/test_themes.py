import json
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest

from app import models
from app.themes import verify_quotes

REAL = [
    ("search_with_contacts", 10, "Found three companies hiring with the right people to call."),
    ("search_no_contacts", 4, "Without contacts this is just a job board."),
    ("search_no_contacts", 5, "No names for any company. I'll go back to my old process."),
]


class FakeMessages:
    def __init__(self, reply=None, error=None, stop_reason="end_turn"):
        self.reply, self.error, self.stop_reason, self.calls = reply, error, stop_reason, []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        if self.error:
            raise self.error
        text = json.dumps(self.reply)
        return SimpleNamespace(
            content=[SimpleNamespace(type="text", text=text)], stop_reason=self.stop_reason
        )


def fake_client(messages):
    return SimpleNamespace(beta=SimpleNamespace(messages=messages))


def reply(quotes):
    return {
        "groups": [
            {
                "outcome": "Results, no contacts",
                "themes": [
                    {
                        "title": "Missing decision-makers",
                        "summary": "Users see who is hiring but cannot act without names.",
                        "count": 2,
                        "quotes": quotes,
                    }
                ],
            }
        ]
    }


@pytest.fixture
def comments(db, survey):
    for i, (intent, score, comment) in enumerate(REAL):
        db.add(
            models.Response(
                customer_id=survey.customer_id,
                survey_id=survey.id,
                intent=intent,
                score=score,
                comment=comment,
                respondent_id=f"secret_rid_{i:04d}",
                meta={"query": "PRIVATE-QUERY-TEXT"},
                created_at=datetime.now(UTC),
            )
        )
    db.commit()


@pytest.fixture
def ai(app):
    app.state.settings.anthropic_api_key = "test-key"
    messages = FakeMessages(reply(["Without contacts this is just a job board."]))
    app.state.themes_client_factory = lambda settings: fake_client(messages)
    return messages


def csrf(client):
    page = client.get("/admin/demo")
    return page.text.split('name="csrf" value="')[1].split('"')[0]


def post(client, survey, token=None):
    return client.post(
        "/admin/demo/themes",
        data={"csrf": token if token is not None else csrf(client), "survey": survey.id},
    )


def test_requires_login_and_csrf(client, admin, survey, ai):
    assert post(admin, survey, token="").status_code == 403


def test_unavailable_without_api_key(admin, survey, comments):
    r = post(admin, survey)
    assert r.status_code == 503
    assert "ANTHROPIC_API_KEY" in r.json()["error"]


def test_returns_themes_and_sends_only_comments_scores_and_outcomes(admin, survey, comments, ai):
    r = post(admin, survey)
    assert r.status_code == 200, r.text
    body = r.json()
    theme = body["groups"][0]["themes"][0]
    assert theme["quotes"] == ["Without contacts this is just a job board."]
    assert body["analyzed"] == 3

    call = ai.calls[0]
    prompt = json.dumps(call["messages"])
    assert "Without contacts this is just a job board." in prompt
    assert "Results, no contacts" in prompt
    assert "secret_rid_" not in prompt and "PRIVATE-QUERY-TEXT" not in prompt
    assert survey.id not in prompt
    assert call["model"] == "claude-opus-5"
    assert call["output_config"]["format"]["type"] == "json_schema"
    assert call["fallbacks"] == "default"
    assert "server-side-fallback-2026-07-01" in call["betas"]


def test_invented_quotes_are_dropped(admin, app, survey, comments):
    app.state.settings.anthropic_api_key = "test-key"
    messages = FakeMessages(
        reply(["This product changed my life!", "no names for any company."])  # 1 fake, 1 real
    )
    app.state.themes_client_factory = lambda settings: fake_client(messages)
    theme = post(admin, survey).json()["groups"][0]["themes"][0]
    assert theme["quotes"] == ["no names for any company."]


def test_results_are_cached(admin, survey, comments, ai):
    post(admin, survey)
    post(admin, survey)
    assert len(ai.calls) == 1


def test_api_errors_degrade_gracefully(admin, app, survey, comments):
    app.state.settings.anthropic_api_key = "test-key"
    app.state.themes_client_factory = lambda settings: fake_client(
        FakeMessages(error=RuntimeError("boom"))
    )
    r = post(admin, survey)
    assert r.status_code == 502
    assert "try again" in r.json()["error"].lower()


def test_refusal_is_reported_not_parsed(admin, app, survey, comments):
    app.state.settings.anthropic_api_key = "test-key"
    app.state.themes_client_factory = lambda settings: fake_client(
        FakeMessages(reply([]), stop_reason="refusal")
    )
    assert post(admin, survey).status_code == 502


def test_no_comments_means_no_call(admin, survey, ai):
    r = post(admin, survey)
    assert r.status_code == 200
    assert r.json()["groups"] == [] and ai.calls == []


def test_verify_quotes_matches_ignoring_case_and_spacing():
    comments = ["Great   list, but NO contacts.", "Too slow."]
    assert verify_quotes(["great list, but no contacts", "made up"], comments) == [
        "great list, but no contacts"
    ]
