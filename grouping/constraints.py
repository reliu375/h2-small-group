from collections import Counter

from grouping.initializer import partner_map, target_sizes
from grouping.scorer import apart_pairs, together_pairs


def validate_members(members, num_groups, cfg, closed=()):
    """分组前检查输入：errors 会阻止分组，warnings 只是提醒"""
    errors, warnings = [], []

    dup = [n for n, c in Counter(m.name for m in members).items() if c > 1]
    if dup:
        errors.append(f"名字重复（名字用来匹配配偶和同组心愿，必须唯一）: {'、'.join(dup)}")

    out_of_range = {}
    for m in members:
        if m.fixed_group is not None and not 1 <= m.fixed_group <= num_groups:
            out_of_range.setdefault(m.fixed_group, []).append(m.name)
    for g, names in sorted(out_of_range.items()):
        errors.append(f"只有 {num_groups} 组，但有人固定在第 {g} 组: {'、'.join(names)}")

    pinned = [[m for m in members if m.fixed_group == i + 1] for i in range(num_groups)]
    for g in closed:
        if not pinned[g - 1]:
            errors.append(f"第 {g} 组标为已完成，但没有任何人固定在这一组")
    free_count = sum(m.fixed_group is None for m in members)
    if free_count and len(set(closed)) >= num_groups:
        errors.append(f"所有组都已完成，还有 {free_count} 人无处安排")

    # 希望不同组 × 同组心愿 / 固定
    fixed_of = {m.name: m.fixed_group for m in members}
    together = together_pairs(members)
    for pair in sorted(apart_pairs(members), key=sorted):
        a, b = sorted(pair)
        if pair in together:
            errors.append(f"{a} 和 {b} 同时填了「希望同组」和「希望不同组」")
        if fixed_of[a] is not None and fixed_of[a] == fixed_of[b]:
            warnings.append(f"{a} 和 {b} 希望不同组，但都被固定在第 {fixed_of[a]} 组")
    if errors:
        return errors, warnings

    names = {m.name for m in members}
    for m in members:
        unknown = [n for n in m.together_with if n not in names]
        if unknown:
            warnings.append(f"{m.name} 的同组心愿里有名单上找不到的人: {'、'.join(unknown)}")
        unknown = [n for n in m.apart_from if n not in names]
        if unknown:
            warnings.append(f"{m.name} 的「希望不同组」里有名单上找不到的人: {'、'.join(unknown)}")
        if m.spouse_name and m.spouse_name not in names:
            warnings.append(f"{m.name} 的配偶 {m.spouse_name} 不在名单上")

    targets = target_sizes(members, num_groups, closed)
    no_room = {i + 1 for i in range(num_groups) if targets[i] == len(pinned[i])}
    by_name = {m.name: m for m in members}

    # 同组心愿 × 固定 / 已满的组
    for pair in sorted(together_pairs(members), key=sorted):
        a, b = (by_name[n] for n in sorted(pair))
        if a.fixed_group and b.fixed_group and a.fixed_group != b.fixed_group:
            warnings.append(
                f"{a.name}（第 {a.fixed_group} 组）和 {b.name}（第 {b.fixed_group} 组）"
                f"希望同组，但被固定在不同组"
            )
        for x, y in ((a, b), (b, a)):
            if x.fixed_group in no_room and y.fixed_group is None:
                warnings.append(
                    f"{y.name} 希望和 {x.name} 同组，但第 {x.fixed_group} 组已满/已完成，无法加入"
                )

    # 同组心愿连成的群体比一组还大
    partners = partner_map(members)
    seen = set()
    for m in members:
        if m.name in seen:
            continue
        cluster, stack = set(), [m.name]
        while stack:
            n = stack.pop()
            if n not in cluster:
                cluster.add(n)
                stack.extend(partners[n] - cluster)
        seen |= cluster
        for pair in sorted(apart_pairs([by_name[n] for n in cluster]), key=sorted):
            a, b = sorted(pair)
            warnings.append(
                f"{a} 和 {b} 希望不同组，但同组心愿把他们连在了一起"
                f"（{'、'.join(sorted(cluster))}），会按 together / apart 权重取舍"
            )
        if len(cluster) > max(targets):
            warnings.append(
                f"同组心愿连成了 {len(cluster)} 人的群体，超过每组人数（{max(targets)}），"
                f"不可能全部同组: {'、'.join(sorted(cluster))}"
            )

    # 固定 / 已完成的组 × 核心同工、查经同工
    for g in sorted(no_room):
        group = pinned[g - 1]
        if not any(m.is_core for m in group):
            warnings.append(f"第 {g} 组已满/已完成，但没有核心同工，系统无法补上")
        leaders = sum(m.is_bible_leader for m in group)
        if leaders < cfg["min_bible_leaders_per_group"]:
            warnings.append(
                f"第 {g} 组已满/已完成，但只有 {leaders} 位查经同工，系统无法补上"
            )
    needs_core = [
        i + 1 for i in range(num_groups)
        if i + 1 not in no_room and not any(m.is_core for m in pinned[i])
    ]
    free_cores = sum(m.is_core and m.fixed_group is None for m in members)
    if free_cores < len(needs_core):
        warnings.append(
            f"还有 {len(needs_core)} 个组没有固定的核心同工，但可安排的核心同工只有 {free_cores} 位"
        )

    return errors, warnings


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

    group_of = {m.name: i + 1 for i, g in enumerate(groups) for m in g}
    for i, g in enumerate(groups):
        for pair in sorted(apart_pairs(g), key=sorted):
            a, b = sorted(pair)
            warnings.append(f"⚠️ {a} 和 {b} 希望不同组，但都在第 {i+1} 组")
    everyone = [m for g in groups for m in g]
    met = set().union(*(together_pairs(g) for g in groups))
    for pair in sorted(together_pairs(everyone) - met, key=sorted):
        a, b = sorted(pair)
        warnings.append(
            f"⚠️ {a}（第 {group_of[a]} 组）和 {b}（第 {group_of[b]} 组）希望同组，未能满足"
        )

    return warnings
