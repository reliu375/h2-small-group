"""成员之间的关系：希望同组（together_with）/ 希望不同组（apart_from）

关系是双向的：任何一方在自己那一行填写即可。名单上找不到的名字会被忽略。
"""
from grouping.models import Member

TOGETHER = "together_with"
APART = "apart_from"


def _pairs(members: list[Member], attr: str) -> set[frozenset[str]]:
    names = {m.name for m in members}
    return {
        frozenset((m.name, other))
        for m in members
        for other in getattr(m, attr)
        if other in names
    }


def together_pairs(members: list[Member]) -> set[frozenset[str]]:
    """members 内部、双方都在场的同组心愿（每对只算一次）"""
    return _pairs(members, TOGETHER)


def apart_pairs(members: list[Member]) -> set[frozenset[str]]:
    """members 内部、希望不同组却都在场的两人（每对只算一次）"""
    return _pairs(members, APART)


def partner_map(members: list[Member], attr: str = TOGETHER) -> dict[str, set[str]]:
    """name -> 和他有 attr 关系的人"""
    partners = {m.name: set() for m in members}
    for m in members:
        for other in getattr(m, attr):
            if other in partners:
                partners[m.name].add(other)
                partners[other].add(m.name)
    return partners


def together_clusters(members: list[Member]) -> list[set[str]]:
    """同组心愿连成的群体（A 想和 B、B 想和 C → {A, B, C}），包括单独一人的群体"""
    partners = partner_map(members)
    seen, clusters = set(), []
    for m in members:
        if m.name in seen:
            continue
        cluster, stack = set(), [m.name]
        while stack:
            name = stack.pop()
            if name not in cluster:
                cluster.add(name)
                stack.extend(partners[name] - cluster)
        seen |= cluster
        clusters.append(cluster)
    return clusters
