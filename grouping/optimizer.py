import random
from grouping.scorer import group_score


def optimize(groups, global_stats, cfg):
    for _ in range(cfg["optimization_rounds"]):
        g1, g2 = random.sample(range(len(groups)), 2)
        if not groups[g1] or not groups[g2]:
            continue

        m1 = random.choice(groups[g1])
        m2 = random.choice(groups[g2])

        # --- 核心同工硬约束 ---
        def violates_core_constraint(group, removed, added):
            # 如果移除的是核心同工，且组里没有别的核心同工
            if removed.is_core and not any(
                m.is_core for m in group if m != removed
            ):
                # 如果交换过去的新成员不是核心同工，就违背硬约束
                return not added.is_core
            return False

        if violates_core_constraint(groups[g1], m1, m2):
            continue
        if violates_core_constraint(groups[g2], m2, m1):
            continue
        # ------------------------

        # 计算分数
        before = (
            group_score(groups[g1], global_stats, cfg) +
            group_score(groups[g2], global_stats, cfg)
        )

        # 执行 swap
        groups[g1].remove(m1)
        groups[g2].remove(m2)
        groups[g1].append(m2)
        groups[g2].append(m1)

        after = (
            group_score(groups[g1], global_stats, cfg) +
            group_score(groups[g2], global_stats, cfg)
        )

        # 如果分数下降，回滚
        if after < before:
            groups[g1].remove(m2)
            groups[g2].remove(m1)
            groups[g1].append(m1)
            groups[g2].append(m2)

    return groups
