def check_constraints(groups, cfg):
    warnings = []

    for i, g in enumerate(groups):
        bible_leaders = sum(m.is_bible_leader for m in g)
        if bible_leaders < cfg["min_bible_leaders_per_group"]:
            warnings.append(
                f"⚠️ 第 {i+1} 组只有 {bible_leaders} 位查经同工"
            )

        core_leaders = sum(m.is_core for m in g)
        if core_leaders < 1:
            warnings.append(
                f"⚠️ 第 {i+1} 组没有核心同工"
            )

        if all(not m.married for m in g):
            warnings.append(
                f"⚠️ 第 {i+1} 组全部为未婚成员"
            )

    return warnings
