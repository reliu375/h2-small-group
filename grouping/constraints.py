"""分组前检查输入（validate_input），分组后检查结果（check_result）"""
from collections import Counter

from grouping.initializer import size_bounds
from grouping.relations import apart_pairs, together_clusters, together_pairs


def _names(names):
    return "、".join(sorted(names))


def validate_input(members, num_groups, cfg, closed=()):
    """返回 (errors, warnings)：errors 会阻止分组，warnings 只是提醒"""
    errors = _input_errors(members, num_groups, closed)
    warnings = _apart_pinned_warnings(members)
    if errors:
        return errors, warnings

    bounds = size_bounds(members, num_groups, closed, cfg["max_size_diff"])
    pinned = [[m for m in members if m.fixed_group == i + 1] for i in range(num_groups)]
    # 固定的人已经达到人数上限的组（包括已完成的组）：系统不会再往里加人
    no_room = {i + 1 for i, (_, hi) in enumerate(bounds) if len(pinned[i]) >= hi}

    warnings += _unknown_name_warnings(members)
    warnings += _together_warnings(members, no_room, max(hi for _, hi in bounds))
    warnings += _leader_warnings(members, pinned, no_room, cfg)
    return errors, warnings


def _input_errors(members, num_groups, closed):
    errors = []
    dup = [n for n, c in Counter(m.name for m in members).items() if c > 1]
    if dup:
        errors.append(f"名字重复（名字用来匹配配偶和同组心愿，必须唯一）: {_names(dup)}")

    if len(members) < num_groups:
        errors.append(f"名单只有 {len(members)} 人，少于小组数 {num_groups}")

    out_of_range = {}
    for m in members:
        if m.fixed_group is not None and not 1 <= m.fixed_group <= num_groups:
            out_of_range.setdefault(m.fixed_group, []).append(m.name)
    for g, names in sorted(out_of_range.items()):
        errors.append(f"只有 {num_groups} 组，但有人固定在第 {g} 组: {_names(names)}")

    pinned_groups = {m.fixed_group for m in members}
    for g in sorted(closed):
        if g > num_groups:
            errors.append(f"第 {g} 组标为已完成，但只有 {num_groups} 组")
        elif g not in pinned_groups:
            errors.append(f"第 {g} 组标为已完成，但没有任何人固定在这一组")
    free_count = sum(m.fixed_group is None for m in members)
    open_count = sum(g not in closed for g in range(1, num_groups + 1))
    if free_count and open_count == 0:
        errors.append(f"所有组都已完成，还有 {free_count} 人无处安排")

    together = together_pairs(members)
    for pair in sorted(apart_pairs(members), key=sorted):
        if pair in together:
            a, b = sorted(pair)
            errors.append(f"{a} 和 {b} 同时填了「希望同组」和「希望不同组」")
    return errors


def _apart_pinned_warnings(members):
    fixed_of = {m.name: m.fixed_group for m in members}
    warnings = []
    for pair in sorted(apart_pairs(members), key=sorted):
        a, b = sorted(pair)
        if fixed_of[a] is not None and fixed_of[a] == fixed_of[b]:
            warnings.append(f"{a} 和 {b} 希望不同组，但都被固定在第 {fixed_of[a]} 组")
    return warnings


def _unknown_name_warnings(members):
    names = {m.name for m in members}
    warnings = []
    for m in members:
        unknown = [n for n in m.together_with if n not in names]
        if unknown:
            warnings.append(f"{m.name} 的同组心愿里有名单上找不到的人: {'、'.join(unknown)}")
        unknown = [n for n in m.apart_from if n not in names]
        if unknown:
            warnings.append(f"{m.name} 的「希望不同组」里有名单上找不到的人: {'、'.join(unknown)}")
        if m.spouse_name and m.spouse_name not in names:
            warnings.append(f"{m.name} 的配偶 {m.spouse_name} 不在名单上")
    return warnings


def _together_warnings(members, no_room, max_size):
    """同组心愿 × 固定 / 已满的组 / 希望不同组 / 组的人数"""
    by_name = {m.name: m for m in members}
    warnings = []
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

    for cluster in together_clusters(members):
        for pair in sorted(apart_pairs([by_name[n] for n in cluster]), key=sorted):
            a, b = sorted(pair)
            warnings.append(
                f"{a} 和 {b} 希望不同组，但同组心愿把他们连在了一起"
                f"（{_names(cluster)}），会按 together / apart 权重取舍"
            )
        if len(cluster) > max_size:
            warnings.append(
                f"同组心愿连成了 {len(cluster)} 人的群体，超过每组人数（{max_size}），"
                f"不可能全部同组: {_names(cluster)}"
            )
    return warnings


def _leader_warnings(members, pinned, no_room, cfg):
    """固定 / 已完成的组 × 核心同工、查经同工"""
    warnings = []
    for g in sorted(no_room):
        group = pinned[g - 1]
        if not any(m.is_core for m in group):
            warnings.append(f"第 {g} 组已满/已完成，但没有核心同工，系统无法补上")
        leaders = sum(m.is_bible_leader for m in group)
        if leaders < cfg["min_bible_leaders_per_group"]:
            warnings.append(f"第 {g} 组已满/已完成，但只有 {leaders} 位查经同工，系统无法补上")

    needs_core = [
        i + 1 for i, group in enumerate(pinned)
        if i + 1 not in no_room and not any(m.is_core for m in group)
    ]
    free_cores = sum(m.is_core and m.fixed_group is None for m in members)
    if free_cores < len(needs_core):
        warnings.append(
            f"还有 {len(needs_core)} 个组没有固定的核心同工，但可安排的核心同工只有 {free_cores} 位"
        )
    return warnings


def check_result(groups, cfg):
    """分组后的提醒：每组的同工 / 婚姻情况，以及没满足的同组 / 不同组心愿"""
    warnings = []
    for i, g in enumerate(groups, start=1):
        bible_leaders = sum(m.is_bible_leader for m in g)
        if bible_leaders < cfg["min_bible_leaders_per_group"]:
            warnings.append(f"⚠️ 第 {i} 组只有 {bible_leaders} 位查经同工")
        if not any(m.is_core for m in g):
            warnings.append(f"⚠️ 第 {i} 组没有核心同工")
        if not any(m.married for m in g):
            warnings.append(f"⚠️ 第 {i} 组全部为未婚成员")

    for i, g in enumerate(groups, start=1):
        for pair in sorted(apart_pairs(g), key=sorted):
            a, b = sorted(pair)
            warnings.append(f"⚠️ {a} 和 {b} 希望不同组，但都在第 {i} 组")

    group_of = {m.name: i for i, g in enumerate(groups, start=1) for m in g}
    everyone = [m for g in groups for m in g]
    met = set().union(*(together_pairs(g) for g in groups))
    for pair in sorted(together_pairs(everyone) - met, key=sorted):
        a, b = sorted(pair)
        warnings.append(
            f"⚠️ {a}（第 {group_of[a]} 组）和 {b}（第 {group_of[b]} 组）希望同组，未能满足"
        )
    return warnings
