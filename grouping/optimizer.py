import random

from grouping.initializer import size_bounds, target_sizes
from grouping.relations import partner_map
from grouping.scorer import group_score

BLOCK_MOVE_RATE = 0.3  # 多少比例的轮次连同同组心愿的伙伴一起走
ONE_WAY_RATE = 0.3     # 允许人数浮动时，多少比例的轮次只搬过去、不换回来


def optimize(groups, global_stats, cfg, closed, seed=None):
    """随机交换（或搬动）两组里可移动的人，分数不降就保留。seed 相同 → 结果相同。

    closed：已完成的组号（必填，漏传会让人被搬进已完成的组）。

    不会违反：固定的人不动；已完成的组不变；有核心同工的组不会失去最后一位核心同工；
    各组人数不超出 size_bounds（cfg["max_size_diff"] = 0 时人数完全不变）。
    """
    rng = random.Random(seed)
    everyone = [m for g in groups for m in g]
    partners = partner_map(everyone)
    slack = cfg["max_size_diff"]
    targets = target_sizes(everyone, len(groups), closed)
    bounds = size_bounds(everyone, len(groups), closed, slack)

    def free(group):
        return [m for m in group if m.fixed_group is None]

    def has_core(group):
        return any(m.is_core for m in group)

    def score(i, group):
        return group_score(group, global_stats, cfg, target_size=targets[i])

    for _ in range(cfg["optimization_rounds"]):
        g1, g2 = rng.sample(range(len(groups)), 2)
        free1 = free(groups[g1])
        if not free1:
            continue

        # 选出要走的人；整块移动时，同组且可移动的心愿伙伴一起走
        m1 = rng.choice(free1)
        out1 = [m1]
        if rng.random() < BLOCK_MOVE_RATE:
            out1 += [m for m in free1 if m is not m1 and m.name in partners[m1.name]]

        if slack and rng.random() < ONE_WAY_RATE:
            # 只搬过去：两组人数各变 len(out1)，不能超出上下限
            if (len(groups[g1]) - len(out1) < bounds[g1][0]
                    or len(groups[g2]) + len(out1) > bounds[g2][1]):
                continue
            out2 = []
        else:
            free2 = free(groups[g2])
            if len(out1) > len(free2):
                continue
            out2 = rng.sample(free2, len(out1))

        old1, old2 = groups[g1], groups[g2]
        leaving = {id(m) for m in out1 + out2}
        new1 = [m for m in old1 if id(m) not in leaving] + out2
        new2 = [m for m in old2 if id(m) not in leaving] + out1

        lost_core = (
            (has_core(old1) and not has_core(new1)) or
            (has_core(old2) and not has_core(new2))
        )
        if lost_core:
            continue
        before = score(g1, old1) + score(g2, old2)
        after = score(g1, new1) + score(g2, new2)
        if after >= before:
            groups[g1], groups[g2] = new1, new2

    return groups
