from grouping.metrics import RATIO_TESTS, leader_quality, leaders_present, share
from grouping.relations import apart_pairs, together_pairs

EMPTY_GROUP_SCORE = -1e9
OVER_TOLERANCE_SLOPE = 10     # 比例超出容忍度后，每多偏离一点的罚分是原来的几倍
LEADER_SHORTFALL_FACTOR = 10  # 查经同工少于最低人数时，每少一位的罚分是 bible_leaders 权重的几倍


def _ratio_penalty(diff, tolerance, weight):
    """容忍度以内线性罚分；超出后斜率变陡，但保持连续"""
    if diff > tolerance:
        return (tolerance + (diff - tolerance) * OVER_TOLERANCE_SLOPE) * weight
    return diff * weight


def group_score(group, global_stats, cfg, target_size=None):
    """一组的得分，越高越好。各项都是和全体平均（目标）比较。

    比例、同工人数和同工质量按 global_stats["by_attendance"] 的口径计算（见 grouping/metrics.py）。
    target_size：这一组均分时的人数；给了就按偏离的人数扣分。
    """
    if not group:
        return EMPTY_GROUP_SCORE

    weights = cfg["weights"]
    by_attendance = global_stats["by_attendance"]
    score = 0.0

    expected = sum(m.attendance for m in group)
    score -= weights["attendance"] * abs(expected - global_stats["expected_per_group"])

    if target_size is not None:
        score -= weights["size"] * abs(len(group) - target_size)

    for attr in RATIO_TESTS:
        score -= _ratio_penalty(
            abs(share(group, attr, by_attendance) - global_stats[attr]),
            cfg["tolerance"][attr],
            weights[attr],
        )

    # 查经同工：人数（或预计到场人数）接近平均值；名单上的人数低于最低人数时重罚
    leader_target = global_stats[
        "leaders_present_per_group" if by_attendance else "bible_leaders_per_group"
    ]
    score -= weights["bible_leaders"] * abs(leaders_present(group, by_attendance) - leader_target)
    shortfall = max(0, cfg["min_bible_leaders_per_group"] - leaders_present(group, False))
    score -= weights["bible_leaders"] * LEADER_SHORTFALL_FACTOR * shortfall

    # 同工质量：各组均衡（总和固定，所以比较的是与平均值的差距）
    score -= weights["leader_quality"] * abs(
        leader_quality(group, by_attendance) - global_stats["leader_quality_per_group"]
    )

    names_in_group = {m.name for m in group}
    couples = {
        frozenset((m.name, m.spouse_name))
        for m in group
        if m.spouse_name and m.spouse_name != m.name
        and m.spouse_name in names_in_group
    }
    score += len(couples) * weights["spouse_bonus"]  # 每对夫妻算 1 次

    score += len(together_pairs(group)) * weights["together"]
    score -= len(apart_pairs(group)) * weights["apart"]

    return score
