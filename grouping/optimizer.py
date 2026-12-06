import random
from grouping.relations import partner_map
from grouping.scorer import group_score

BLOCK_MOVE_RATE = 0.3  # 多少比例的轮次连同心愿伙伴一起换


def optimize(groups, global_stats, cfg, seed=None):
    """随机交换两组里可移动的人，分数不降就保留。seed 相同 → 结果相同"""
    rng = random.Random(seed)
    partners = partner_map([m for g in groups for m in g])

    def free(group):
        return [m for m in group if m.fixed_group is None]

    def has_core(group):
        return any(m.is_core for m in group)

    for _ in range(cfg["optimization_rounds"]):
        g1, g2 = rng.sample(range(len(groups)), 2)
        free1, free2 = free(groups[g1]), free(groups[g2])
        if not free1 or not free2:
            continue

        # 选出要换走的人；整块移动时，同组且可移动的心愿伙伴一起走
        m1 = rng.choice(free1)
        out1 = [m1]
        if rng.random() < BLOCK_MOVE_RATE:
            out1 += [m for m in free1 if m is not m1 and m.name in partners[m1.name]]
        if len(out1) > len(free2):
            continue
        out2 = rng.sample(free2, len(out1))

        old1, old2 = groups[g1], groups[g2]
        before = (
            group_score(old1, global_stats, cfg) +
            group_score(old2, global_stats, cfg)
        )

        # 执行 swap
        leaving = {id(m) for m in out1 + out2}
        new1 = [m for m in old1 if id(m) not in leaving] + out2
        new2 = [m for m in old2 if id(m) not in leaving] + out1
        groups[g1], groups[g2] = new1, new2

        after = (
            group_score(new1, global_stats, cfg) +
            group_score(new2, global_stats, cfg)
        )

        # 硬约束：原来有核心同工的组不能被换空；分数下降也回滚
        lost_core = (
            (has_core(old1) and not has_core(new1)) or
            (has_core(old2) and not has_core(new2))
        )
        if lost_core or after < before:
            groups[g1], groups[g2] = old1, old2

    return groups
