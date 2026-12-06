import logging


def partner_map(members, attr="together_with"):
    """name -> 希望同组（或 attr="apart_from"：希望不同组）的人，双向：任何一方填写即可"""
    partners = {m.name: set() for m in members}
    for m in members:
        for other in getattr(m, attr):
            if other in partners:
                partners[m.name].add(other)
                partners[other].add(m.name)
    return partners


def target_sizes(members, num_groups, closed=()):
    """固定成员之外的人逐个补给当前最小的开放组（注水法），得到各组最终人数"""
    sizes = [0] * num_groups
    for m in members:
        if m.fixed_group is not None:
            sizes[m.fixed_group - 1] += 1

    open_groups = [i for i in range(num_groups) if i + 1 not in closed]
    free = sum(m.fixed_group is None for m in members)
    for _ in range(free):
        i = min(open_groups, key=lambda i: (sizes[i], i))
        sizes[i] += 1
    return sizes


def initial_assignment(members, num_groups, closed=()):
    groups = [[] for _ in range(num_groups)]
    targets = target_sizes(members, num_groups, closed)
    partners = partner_map(members)
    apart = partner_map(members, "apart_from")

    # ⓪ 已固定的人先放进各自的组
    for m in members:
        if m.fixed_group is not None:
            groups[m.fixed_group - 1].append(m)

    free = [m for m in members if m.fixed_group is None]
    core_leaders = [m for m in free if m.is_core]
    other_leaders = [m for m in free if m.is_bible_leader and not m.is_core]
    others = [m for m in free if not m.is_core and not m.is_bible_leader]

    if sum(m.is_core for m in members) < num_groups:
        # 核心同工不足 → 警告
        logging.warning(
            f"⚠️ 核心同工只有 {sum(m.is_core for m in members)} 位，少于小组数 {num_groups}。无法每组都有核心同工。"
        )

    def place(m, tier_count):
        def key(i):
            g = groups[i]
            conflict = any(p.name in apart[m.name] for p in g)
            no_partner = not any(p.name in partners[m.name] for p in g)
            count = tier_count(g)
            # 先避开希望不同组的人；核心同工再保证每组有核心，再考虑同组心愿；其他人：先同组心愿，再均衡
            if m.is_core:
                return (conflict, count, no_partner, len(g), i)
            return (conflict, no_partner, count, len(g), i)

        room = [i for i in range(num_groups) if len(groups[i]) < targets[i]]
        groups[min(room, key=key)].append(m)

    # ① 核心同工  ② 其他查经同工  ③ 普通成员
    for m in core_leaders:
        place(m, lambda g: sum(x.is_core for x in g))
    for m in other_leaders:
        place(m, lambda g: sum(x.is_bible_leader for x in g))
    for m in others:
        place(m, len)

    return groups
