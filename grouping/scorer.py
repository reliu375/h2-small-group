def leader_points(m):
    if not m.is_bible_leader:
        return 0
    return (
        (2 if m.is_core else 1) +
        (1 if m.experience == "senior" else 0)
    )


def _pairs(members, attr):
    names = {m.name for m in members}
    return {
        frozenset((m.name, other))
        for m in members
        for other in getattr(m, attr)
        if other in names
    }


def together_pairs(members):
    """members 内部、双方都在场的同组心愿（每对只算一次）"""
    return _pairs(members, "together_with")


def apart_pairs(members):
    """members 内部、希望不同组却在一起的人（每对只算一次）"""
    return _pairs(members, "apart_from")


def group_score(group, global_stats, cfg):
    if not group:
        return -1e9

    score = 0.0

    expected = sum(m.attendance for m in group)
    score -= cfg["weights"]["attendance"] * abs(
        expected - global_stats["expected_per_group"]
    )

    def penalize(diff, tol, weight):
        # 超出容忍度后斜率变为 10 倍，但保持连续
        if diff > tol:
            return (tol + (diff - tol) * 10) * weight
        return diff * weight

    gender_ratio = sum(m.gender == "M" for m in group) / len(group)
    score -= penalize(
        abs(gender_ratio - global_stats["gender"]),
        cfg["tolerance"]["gender"],
        cfg["weights"]["gender"],
    )

    for attr in ["married", "christian"]:
        ratio = sum(getattr(m, attr) for m in group) / len(group)
        score -= penalize(
            abs(ratio - global_stats[attr]),
            cfg["tolerance"][attr],
            cfg["weights"][attr],
        )

    # 查经同工人数：接近平均值，低于最低人数时重罚
    bible_leaders = sum(m.is_bible_leader for m in group)
    score -= cfg["weights"]["bible_leaders"] * abs(
        bible_leaders - global_stats["bible_leaders_per_group"]
    )
    shortfall = max(0, cfg["min_bible_leaders_per_group"] - bible_leaders)
    score -= cfg["weights"]["bible_leaders"] * 10 * shortfall

    # 同工质量：各组均衡（总和固定，所以比较的是与平均值的差距）
    leader_quality = sum(leader_points(m) for m in group)
    score -= cfg["weights"]["leader_quality"] * abs(
        leader_quality - global_stats["leader_quality_per_group"]
    )

    names_in_group = {m.name for m in group}
    couples = {
        frozenset((m.name, m.spouse_name))
        for m in group
        if m.spouse_name and m.spouse_name != m.name
        and m.spouse_name in names_in_group
    }
    score += len(couples) * cfg["weights"]["spouse_bonus"]  # 每对夫妻算 1 次

    score += len(together_pairs(group)) * cfg["weights"]["together"]
    score -= len(apart_pairs(group)) * cfg["weights"]["apart"]

    return score
