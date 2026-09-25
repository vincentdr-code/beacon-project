from app.nps import classify, distribution, summarize


def test_classify_boundaries():
    scores = (0, 6, 7, 8, 9, 10)
    expected = ["detractor", "detractor", "passive", "passive", "promoter", "promoter"]
    assert [classify(s) for s in scores] == expected


def test_summarize_empty():
    s = summarize([])
    assert s.count == 0
    assert s.nps is None and s.average is None and s.promoter_pct is None


def test_summarize_mixed():
    s = summarize([10, 9, 8, 7, 3])
    assert (s.promoters, s.passives, s.detractors) == (2, 2, 1)
    assert (s.promoter_pct, s.passive_pct, s.detractor_pct) == (40.0, 40.0, 20.0)
    assert s.nps == 20
    assert s.average == 7.4


def test_nps_rounds_half_up():
    # 5 promoters, 3 passives -> 62.5 -> 63
    assert summarize([10] * 5 + [8] * 3).nps == 63


def test_nps_rounds_negative_half_away_from_zero():
    # 3 detractors, 5 passives -> -37.5 -> -38
    assert summarize([0] * 3 + [7] * 5).nps == -38


def test_all_detractors_is_minus_100():
    assert summarize([0, 3, 6]).nps == -100


def test_distribution_counts_each_score():
    d = distribution([0, 10, 10, 5])
    assert len(d) == 11
    assert d[0] == 1 and d[5] == 1 and d[10] == 2 and sum(d) == 4
