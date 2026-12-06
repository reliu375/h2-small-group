from grouping.relations import apart_pairs, together_pairs

EMPTY_GROUP_SCORE = -1e9
OVER_TOLERANCE_SLOPE = 10     # 比例超出容忍度后，每多偏离一点的罚分是原来的几倍
LEADER_SHORTFALL_FACTOR = 10  # 查经同工少于最低人数时，每少一位的罚分是 bible_leaders 权重的几倍


def leader_points(m):
    """查经同工的带领能力：核心 2 分 / 其他 1 分，资深再 +1；非查经同工 0 分"""
    if not m.is_bible_leader:
        return 0
    return (
        (2 if m.is_core else 1) +
        (1 if m.experience == "senior" else 0)
    )


def _ratio_penalty(diff, tolerance, weight):
    """容忍度以内线性罚分；超出后斜率变陡，但保持连续"""
    if diff > tolerance:
        return (tolerance + (diff - tolerance) * OVER_TOLERANCE_SLOPE) * weight
    return diff * weight


def group_score(group, global_stats, cfg):
    """一组的得分，越高越好。各项都是和全体平均（目标）比较"""
    if not group:
        return EMPTY_GROUP_SCORE

    weights = cfg["weights"]
    score = 0.0

    expected = sum(m.attendance for m in group)
    score -= weights["attendance"] * abs(expected - global_stats["expected_per_group"])

    ratios = {
        "gender": sum(m.gender == "M" for m in group) / len(group),
        "married": sum(m.married for m in group) / len(group),
        "christian": sum(m.christian for m in group) / len(group),
    }
    for attr, ratio in ratios.items():
        score -= _ratio_penalty(
            abs(ratio - global_stats[attr]), cfg["tolerance"][attr], weights[attr]
        )

    # 查经同工人数：接近平均值，低于最低人数时重罚
    bible_leaders = sum(m.is_bible_leader for m in group)
    score -= weights["bible_leaders"] * abs(
        bible_leaders - global_stats["bible_leaders_per_group"]
    )
    shortfall = max(0, cfg["min_bible_leaders_per_group"] - bible_leaders)
    score -= weights["bible_leaders"] * LEADER_SHORTFALL_FACTOR * shortfall

    # 同工质量：各组均衡（总和固定，所以比较的是与平均值的差距）
    leader_quality = sum(leader_points(m) for m in group)
    score -= weights["leader_quality"] * abs(
        leader_quality - global_stats["leader_quality_per_group"]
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
