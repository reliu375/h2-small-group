def group_score(group, global_stats, cfg):
    if not group:
        return -1e9

    score = 0.0

    expected = sum(m.attendance for m in group)
    score -= cfg["weights"]["attendance"] * abs(
        expected - global_stats["expected_per_group"]
    )

    def penalize(diff, tol, weight):
        return (diff - tol) * 10 * weight if diff > tol else diff * weight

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

    leader_quality = 0
    for m in group:
        if m.is_bible_leader:
            leader_quality += (
                (2 if m.is_core else 1) +
                (1 if m.availability == "high" else 0) +
                (1 if m.experience == "senior" else 0)
            )
    
    spouse_bonus = 0
    names_in_group = {m.name for m in group}
    for m in group:
        if m.spouse_name and m.spouse_name in names_in_group:
            spouse_bonus += 1  # 每对夫妻算 1 分
    score += spouse_bonus * cfg.get("weights", {}).get("spouse_bonus", 2.0)

    score += cfg["weights"]["leader_quality"] * leader_quality
    return score
