from grouping.metrics import RATIO_TESTS, leader_quality, leaders_present, share


def compute_global_stats(members, num_groups, by_attendance=True):
    """全体的平均值，也就是每组的目标值。by_attendance 的含义见 grouping/metrics.py"""
    stats = {attr: share(members, attr, by_attendance) for attr in RATIO_TESTS}
    stats.update({
        "by_attendance": by_attendance,
        "size_per_group": len(members) / num_groups,
        "expected_per_group": sum(m.attendance for m in members) / num_groups,
        "bible_leaders_per_group": leaders_present(members, by_attendance=False) / num_groups,
        "leaders_present_per_group": leaders_present(members, by_attendance=True) / num_groups,
        "leader_quality_per_group": leader_quality(members, by_attendance) / num_groups,
    })
    return stats
