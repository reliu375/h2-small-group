import pytest

from grouping.initializer import initial_assignment, target_sizes
from grouping.optimizer import optimize
from grouping.relations import apart_pairs, together_clusters, together_pairs
from tests.conftest import make_member, make_roster
from utils.stats import compute_global_stats


def run(members, num_groups, cfg, closed=(), seed=0):
    stats = compute_global_stats(members, num_groups)
    return optimize(initial_assignment(members, num_groups, closed), stats, cfg, seed=seed)


def names(groups):
    return [sorted(m.name for m in g) for g in groups]


def test_target_sizes_fill_smallest_open_group():
    members = make_roster(size=10)
    for m in members[:4]:
        m.fixed_group = 1
    assert target_sizes(members, 3) == [4, 3, 3]
    assert target_sizes(members, 3, closed=[1]) == [4, 3, 3]
    members[4].fixed_group = 2
    assert target_sizes(members, 3, closed=[2]) == [5, 1, 4]  # 平手时给组号小的


@pytest.mark.parametrize("seed", range(5))
def test_optimizer_keeps_hard_rules(cfg, seed):
    members = make_roster()
    members[10].fixed_group = 2
    members[11].fixed_group = 3
    members[0].fixed_group = 3
    closed = [3]
    groups = run(members, 6, cfg, closed, seed)

    placed = [m.name for g in groups for m in g]
    assert sorted(placed) == sorted(m.name for m in members)  # 每人恰好一次
    assert [len(g) for g in groups] == target_sizes(members, 6, closed)
    assert all(m in groups[m.fixed_group - 1] for m in members if m.fixed_group)
    assert names([groups[2]]) == [["P00", "P11"]]  # 已完成的组不加人
    assert all(any(m.is_core for m in g) for g in groups)


def test_same_seed_gives_same_result(cfg):
    assert names(run(make_roster(), 6, cfg, seed=7)) == names(run(make_roster(), 6, cfg, seed=7))


def test_together_and_apart_preferences_are_met_when_possible(cfg):
    members = make_roster()
    by_name = {m.name: m for m in members}
    by_name["P20"].together_with = ["P21", "P22"]
    by_name["P30"].apart_from = ["P31"]
    by_name["P32"].apart_from = ["P33"]
    groups = run(members, 6, cfg)
    assert sum(len(together_pairs(g)) for g in groups) == 2
    assert sum(len(apart_pairs(g)) for g in groups) == 0


def test_together_clusters_are_transitive():
    a = make_member("A", together_with=["B"])
    b = make_member("B")
    c = make_member("C", together_with=["B"])
    d = make_member("D")
    assert sorted(map(sorted, together_clusters([a, b, c, d]))) == [["A", "B", "C"], ["D"]]
