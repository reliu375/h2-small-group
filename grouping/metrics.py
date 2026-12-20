"""一组人的各项指标。打分（scorer）、目标值（stats）和网页表格（report）共用，口径一致。

by_attendance=True 时按预计出席加权：每人算 attendance 个人（常来的算 1，偶尔来的算 0.25），
得到的是「一次聚会里大概的情况」；False 时每人都算 1（名单上的人头）。
"""

RATIO_TESTS = {
    "gender": lambda m: m.gender == "M",
    "married": lambda m: m.married,
    "christian": lambda m: m.christian,
}


def _weight(m, by_attendance):
    return m.attendance if by_attendance else 1.0


def share(members, attr, by_attendance):
    """members 中男性 / 已婚 / 基督徒（attr）所占比例"""
    if not members:
        return 0.0
    total = sum(_weight(m, by_attendance) for m in members)
    if total == 0:  # 全都预计不来：退回按人头算
        return share(members, attr, by_attendance=False)
    test = RATIO_TESTS[attr]
    return sum(_weight(m, by_attendance) for m in members if test(m)) / total


def leader_points(m):
    """查经同工的带领能力：核心 2 分 / 其他 1 分，资深再 +1；非查经同工 0 分"""
    if not m.is_bible_leader:
        return 0
    return (
        (2 if m.is_core else 1) +
        (1 if m.experience == "senior" else 0)
    )


def leaders_present(members, by_attendance):
    """查经同工人数（by_attendance 时为预计到场人数）"""
    return sum(_weight(m, by_attendance) for m in members if m.is_bible_leader)


def leader_quality(members, by_attendance):
    """同工质量总分（by_attendance 时按预计出席加权）"""
    return sum(leader_points(m) * _weight(m, by_attendance) for m in members)
