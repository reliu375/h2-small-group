from grouping.metrics import leader_quality, leaders_present, share
from tests.conftest import make_member


def test_share_by_headcount_and_by_attendance():
    regular_woman = make_member("A", gender="F", attendance=1.0)
    occasional_man = make_member("B", gender="M", attendance=0.25)
    group = [regular_woman, occasional_man]
    assert share(group, "gender", by_attendance=False) == 0.5
    assert share(group, "gender", by_attendance=True) == 0.25 / 1.25  # 一次聚会里大约 20% 男性


def test_share_falls_back_to_headcount_when_nobody_is_expected():
    group = [make_member("A", gender="M", attendance=0), make_member("B", gender="F", attendance=0)]
    assert share(group, "gender", by_attendance=True) == 0.5
    assert share([], "gender", by_attendance=True) == 0.0


def test_leaders_present_and_quality():
    group = [
        make_member("A", is_bible_leader=True, is_core=True, experience="senior", attendance=0.5),
        make_member("B", is_bible_leader=True, attendance=1.0),
        make_member("C", attendance=1.0),
    ]
    assert leaders_present(group, by_attendance=False) == 2
    assert leaders_present(group, by_attendance=True) == 1.5
    assert leader_quality(group, by_attendance=False) == 3 + 1
    assert leader_quality(group, by_attendance=True) == 3 * 0.5 + 1
