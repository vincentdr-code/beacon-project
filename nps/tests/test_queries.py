from datetime import UTC, date, datetime, timedelta

import pytest

from app import models
from app.filters import ResponseFilter
from app.nps import summarize
from app.queries import filtered_responses, grouped_by_intent, intent_breakdown

NOW = datetime(2026, 9, 24, 12, 0, tzinfo=UTC)


@pytest.fixture
def data(db, survey):
    other_customer = models.Customer(name="Other", slug="other")
    db.add(other_customer)
    db.flush()
    other = models.Survey(customer_id=other_customer.id, name="Other", slug="other-main")
    db.add(other)
    db.flush()

    rows = [
        # (survey, intent, score, days ago)
        (survey, "signup", 10, 1),
        (survey, "signup", 9, 2),
        (survey, "signup", 3, 40),
        (survey, "renewal", 7, 5),
        (survey, "renewal", 0, 100),
        (other, "signup", 8, 3),
    ]
    for i, (s, intent, score, ago) in enumerate(rows):
        db.add(
            models.Response(
                customer_id=s.customer_id,
                survey_id=s.id,
                intent=intent,
                score=score,
                comment=f"comment {i}",
                respondent_id=f"resp_{i:08d}",
                created_at=NOW - timedelta(days=ago),
            )
        )
    db.commit()
    return {"survey": survey, "other": other}


def scores(rows):
    return [r.score for r in rows]


def f(**params):
    return ResponseFilter.from_params({k: str(v) for k, v in params.items()})


def test_bad_params_are_ignored():
    rf = f(score="eleven", category="great", days=13, sort="random", start="yesterday", group="x")
    assert rf == ResponseFilter()


def test_no_filter_returns_all_sorted_by_score_desc(db, data):
    assert scores(filtered_responses(db, ResponseFilter(), now=NOW)) == [10, 9, 8, 7, 3, 0]


@pytest.mark.parametrize(
    ("params", "expected"),
    [
        ({"sort": "score_asc"}, [0, 3, 7, 8, 9, 10]),
        ({"sort": "newest"}, [10, 9, 8, 7, 3, 0]),
        ({"sort": "oldest"}, [0, 3, 7, 8, 9, 10]),
        ({"intent": "renewal"}, [7, 0]),
        ({"score": 3}, [3]),
        ({"score_min": 7, "score_max": 9}, [9, 8, 7]),
        ({"category": "detractor"}, [3, 0]),
        ({"category": "promoter"}, [10, 9]),
        ({"days": 30}, [10, 9, 8, 7]),
        ({"start": "2026-08-01", "end": "2026-09-21"}, [8, 7, 3]),
    ],
)
def test_filters_and_sorts(db, data, params, expected):
    assert scores(filtered_responses(db, f(**params), now=NOW)) == expected


def test_customer_and_survey_filters(db, data):
    other = data["other"]
    assert scores(filtered_responses(db, f(customer=other.customer_id), now=NOW)) == [8]
    assert scores(filtered_responses(db, f(survey=data["survey"].id), now=NOW)) == [10, 9, 7, 3, 0]


def test_end_date_is_inclusive(db, data):
    # the score-9 response is 2026-09-22 12:00
    assert 9 in scores(filtered_responses(db, f(end=date(2026, 9, 22).isoformat()), now=NOW))


def test_intent_breakdown_ignores_intent_filter_and_matches_summarize(db, data):
    rf = f(intent="renewal", survey=data["survey"].id)
    breakdown = {b.intent: b.summary for b in intent_breakdown(db, rf, now=NOW)}
    assert set(breakdown) == {"signup", "renewal"}
    assert breakdown["signup"] == summarize([10, 9, 3])
    assert breakdown["renewal"] == summarize([7, 0])


def test_grouped_by_intent_orders_groups_by_average(db, data):
    rows = filtered_responses(db, f(survey=data["survey"].id), now=NOW)
    desc = grouped_by_intent(rows, "score_desc")
    assert [g.intent for g in desc] == ["signup", "renewal"]
    assert [r.score for r in desc[0].rows] == [10, 9, 3]
    asc = grouped_by_intent(rows, "score_asc")
    assert [g.intent for g in asc] == ["renewal", "signup"]


def test_to_query_round_trips_and_overrides():
    rf = f(intent="signup", days=30, sort="newest")
    assert ResponseFilter.from_params(dict(rf.query_items())) == rf
    assert "intent=renewal" in rf.to_query(intent="renewal")
    assert "intent" not in rf.to_query(intent=None)
