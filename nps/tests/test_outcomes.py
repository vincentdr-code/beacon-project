from datetime import UTC, datetime, timedelta

from app import models
from app.filters import ResponseFilter
from app.nps import summarize
from app.outcomes import contact_headline, label_for, outcome_line
from app.queries import weekly_trend

NOW = datetime(2026, 9, 25, 12, 0, tzinfo=UTC)


def test_labels_for_known_and_unknown_intents():
    assert label_for("search_with_contacts") == "Got contacts"
    assert label_for("search_no_contacts") == "Results, no contacts"
    assert label_for("search_no_results") == "No results"
    assert label_for("live_audience") == "Live audience"
    assert label_for("signup") == "signup"


def test_outcome_line_from_beacon_meta():
    meta = {
        "results": 8,
        "with_contacts": 2,
        "contact_coverage": 0.25,
        "query": "Construction management firms in the DMV",
        "industry": "construction",
        "location": "Washington, DC",
    }
    assert outcome_line(meta) == (
        "8 results · 2 with contacts · Construction · Washington, DC · "
        "“Construction management firms in the DMV”"
    )


def test_outcome_line_handles_missing_and_odd_meta():
    assert outcome_line(None) == ""
    assert outcome_line({}) == ""
    assert outcome_line({"results": 1}) == "1 result"
    assert outcome_line({"results": 0, "with_contacts": 0}) == "0 results"
    assert outcome_line({"results": "lots", "with_contacts": None, "query": 5}) == ""
    long = outcome_line({"query": "x" * 300})
    assert long.endswith("…”") and len(long) < 140


def test_contact_headline_needs_enough_data_on_both_sides():
    strong = summarize([10, 10, 9, 9, 10])
    weak = summarize([3, 5, 7, 6, 2])
    headline = contact_headline({"search_with_contacts": strong, "search_no_contacts": weak})
    assert headline is not None
    assert headline["delta"] == strong.nps - weak.nps
    assert headline["text"].startswith(
        f"Users who get contacts score {headline['delta']} NPS points higher"
    )
    assert contact_headline({"search_with_contacts": strong}) is None
    assert (
        contact_headline({"search_with_contacts": summarize([10, 9]), "search_no_contacts": weak})
        is None
    )


def test_contact_headline_reports_a_negative_gap_honestly():
    headline = contact_headline(
        {"search_with_contacts": summarize([3, 4, 5]), "search_no_contacts": summarize([10, 9, 10])}
    )
    assert headline is not None and headline["delta"] < 0
    assert "lower" in headline["text"]


def test_weekly_trend_buckets_by_week(db, survey):
    for days_ago, score in [(1, 10), (2, 9), (8, 3), (9, 5), (60, 10)]:
        db.add(
            models.Response(
                customer_id=survey.customer_id,
                survey_id=survey.id,
                score=score,
                respondent_id=f"resp_{days_ago:08d}",
                created_at=NOW - timedelta(days=days_ago),
            )
        )
    db.commit()
    trend = weekly_trend(db, ResponseFilter(survey=survey.id), weeks=4, now=NOW)
    assert len(trend) == 4
    assert [w["count"] for w in trend] == [0, 0, 2, 2]
    assert trend[-1]["nps"] == 100
    assert trend[-2]["nps"] == -100
    assert trend[0]["nps"] is None
    assert trend[-1]["week_start"] < trend[-1]["week_end"]


def test_humanize_market_labels():
    from app.outcomes import humanize

    assert humanize("aerospace_defense") == "Aerospace & defense"
    assert humanize("healthcare_it") == "Healthcare IT"
    assert humanize("mep") == "MEP"
    assert humanize("construction") == "Construction"
    assert humanize("civil engineering") == "Civil engineering"
    assert humanize("Washington, DC") == "Washington, DC"
    assert humanize("MEP") == "MEP"
