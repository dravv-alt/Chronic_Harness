import pytest
from chronic_preview.analytics.statistics import traces, lagged, documentation


def test_reference():
    assert list(traces([6,8,None,2],4,.5)) == [(5,2),(6.5,6),None,(3,-2)]
    xs = [1,1,2,3,4,5,6,7,8,9,None]
    assert lagged(xs,[None]+xs[:-1],1) == (10,10,pytest.approx(1))
    assert lagged(xs,[None]+[-x for x in xs[:-1]],1)[2] == pytest.approx(-1)
    assert lagged(xs,[1]*11)[2] is None
    assert lagged(xs,xs,1) == (9,10,None)
    counts = documentation(["REPORTED_TAKEN"]*24+["REPORTED_SKIPPED"]*3+["UNCONFIRMED"]*3)
    assert counts["REPORTED_TAKEN"] == (24,80)
    assert counts["UNCONFIRMED"] == counts["REPORTED_SKIPPED"] == (3,10)
    assert documentation([])["UNCONFIRMED"] == (0,None)
    with pytest.raises(ValueError):
        documentation(["SCHEDULED"])
