import csv
import io
from datetime import UTC, datetime, timedelta

import pytest

from app import models
from app.csv_export import safe_cell


@pytest.fixture
def responses(db, survey):
    now = datetime.now(UTC)
    rows = [
        ("signup", 10, "Loved the prospect list"),
        ("signup", 9, '=HYPERLINK("http://evil.example")'),
        ("renewal", 4, "<script>alert(1)</script> too slow"),
        ("renewal", 8, None),
    ]
    for i, (intent, score, comment) in enumerate(rows):
        db.add(
            models.Response(
                customer_id=survey.customer_id,
                survey_id=survey.id,
                intent=intent,
                score=score,
                comment=comment,
                respondent_id=f"resp_{i:08d}",
                created_at=now - timedelta(hours=i),
            )
        )
    db.commit()


def test_analytics_requires_login(client):
    assert client.get("/analytics", follow_redirects=False).status_code == 303
    assert client.get("/analytics/export.csv", follow_redirects=False).status_code == 303


def test_analytics_shows_summary(admin, responses):
    r = admin.get("/analytics")
    assert r.status_code == 200
    # 2 promoters, 1 passive, 1 detractor of 4 -> NPS 25, average 7.8
    assert 'data-metric="nps">25<' in r.text
    assert 'data-metric="count">4<' in r.text
    assert 'data-metric="average">7.8<' in r.text


def test_intent_filter_changes_summary(admin, responses):
    r = admin.get("/analytics?intent=renewal")
    assert 'data-metric="count">2<' in r.text
    # breakdown still lists both intents
    assert "?intent=signup" in r.text or "intent=signup" in r.text


def test_comments_are_escaped(admin, responses):
    r = admin.get("/analytics")
    assert "<script>alert(1)</script>" not in r.text
    assert "&lt;script&gt;alert(1)&lt;/script&gt; too slow" in r.text


def test_group_by_intent_renders_groups(admin, responses):
    r = admin.get("/analytics?group=intent")
    assert r.text.count('class="group"') == 2


def test_empty_state(admin):
    r = admin.get("/analytics")
    assert r.status_code == 200
    assert "No responses match" in r.text


def test_csv_export_respects_filters(admin, responses):
    r = admin.get("/analytics/export.csv?intent=signup")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/csv")
    assert 'attachment; filename="nps-responses-' in r.headers["content-disposition"]
    rows = list(csv.DictReader(io.StringIO(r.text)))
    assert len(rows) == 2
    assert {row["intent"] for row in rows} == {"signup"}
    assert rows[0]["category"] == "promoter"
    assert rows[0]["customer"] == "Acme"


def test_csv_neutralizes_formulas(admin, responses):
    r = admin.get("/analytics/export.csv")
    assert "'=HYPERLINK" in r.text


@pytest.mark.parametrize(
    ("value", "expected"),
    [("=1+1", "'=1+1"), ("+x", "'+x"), ("-x", "'-x"), ("@x", "'@x"), ("\tx", "'\tx"), ("ok", "ok")],
)
def test_safe_cell(value, expected):
    assert safe_cell(value) == expected
