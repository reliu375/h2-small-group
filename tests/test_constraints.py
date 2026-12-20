from grouping.constraints import check_result, validate_input
from tests.conftest import make_member, make_roster


def errors_of(members, num_groups, cfg, closed=()):
    return validate_input(members, num_groups, cfg, closed)[0]


def test_valid_roster_has_no_errors(cfg):
    assert errors_of(make_roster(), 6, cfg) == []


def test_duplicate_names(cfg):
    members = make_roster() + [make_member("P00")]
    assert any("名字重复" in e for e in errors_of(members, 6, cfg))


def test_fewer_members_than_groups(cfg):
    assert any("少于小组数" in e for e in errors_of(make_roster(size=3, cores=1, leaders=3), 6, cfg))


def test_pin_out_of_range(cfg):
    members = make_roster()
    members[0].fixed_group = 9
    assert any("第 9 组" in e for e in errors_of(members, 6, cfg))


def test_closed_group_beyond_group_count(cfg):
    assert any("只有 6 组" in e for e in errors_of(make_roster(), 6, cfg, closed=[8]))


def test_closed_group_without_pins(cfg):
    assert any("没有任何人固定" in e for e in errors_of(make_roster(), 6, cfg, closed=[2]))


def test_all_groups_closed_with_free_people(cfg):
    members = make_roster()
    members[0].fixed_group, members[1].fixed_group = 1, 2
    assert any("无处安排" in e for e in errors_of(members, 2, cfg, closed=[1, 2]))


def test_same_pair_together_and_apart(cfg):
    members = make_roster()
    members[0].together_with = ["P01"]
    members[1].apart_from = ["P00"]
    assert any("同时填了" in e for e in errors_of(members, 6, cfg))


def test_warns_about_unknown_names_and_oversized_clusters(cfg):
    members = make_roster(size=12, cores=4, leaders=8)
    members[0].together_with = ["nobody"] + [m.name for m in members[1:8]]
    _, warnings = validate_input(members, 4, cfg)
    assert any("找不到的人: nobody" in w for w in warnings)
    assert any("不可能全部同组" in w for w in warnings)


def test_check_result_reports_unmet_preferences(cfg):
    a, b, c = make_member("A", together_with=["B"]), make_member("B"), make_member("C", apart_from=["A"])
    warnings = check_result([[a, c], [b]], cfg)
    assert any("A（第 1 组）和 B（第 2 组）希望同组" in w for w in warnings)
    assert any("A 和 C 希望不同组" in w for w in warnings)


def test_group_counts_as_full_only_at_its_upper_limit(cfg):
    members = make_roster(size=12, cores=3, leaders=12)
    for m in members[:4]:
        m.fixed_group = 1  # 均分是每组 4 人
    members[4].together_with = ["P00"]

    cfg["max_size_diff"] = 0
    _, warnings = validate_input(members, 3, cfg)
    assert any("第 1 组已满/已完成" in w for w in warnings)

    cfg["max_size_diff"] = 1  # 第 1 组还可以多 1 人
    _, warnings = validate_input(members, 3, cfg)
    assert not any("第 1 组已满/已完成" in w for w in warnings)
