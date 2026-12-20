import pandas as pd

from grouping.relations import APART, apart_pairs, partner_map, together_pairs
from grouping.metrics import leader_quality, leaders_present, share

RATIO_COLUMNS = {"男%": "gender", "已婚%": "married", "基督徒%": "christian"}
HIGHLIGHT = "background-color: rgba(255, 75, 75, 0.25)"  # 网页：半透明，深浅色主题都可读
HIGHLIGHT_EXCEL = "background-color: #FFC7CE"  # Excel 不支持 rgba
AUTO = "自动"  # 固定分组表里表示「由系统安排」


def overview_table(groups, global_stats, closed=()):
    """每组一行统计，最后一行是全体平均（即目标值）。

    男% / 已婚% / 基督徒%、同工质量的口径与打分一致：global_stats["by_attendance"] 时按预计出席加权。
    「查经同工」是名单上的人数（用来对照最低人数），「到场同工」是预计每次到场的人数。
    """
    by_attendance = global_stats["by_attendance"]
    rows = []
    for i, g in enumerate(groups, start=1):
        rows.append({
            "组": f"第 {i} 组",
            "人数": len(g),
            "预计出席": round(sum(m.attendance for m in g), 2),
            **{col: round(100 * share(g, attr, by_attendance)) for col, attr in RATIO_COLUMNS.items()},
            "查经同工": int(leaders_present(g, by_attendance=False)),
            "到场同工": round(leaders_present(g, by_attendance=True), 2),
            "核心同工": sum(m.is_core for m in g),
            "同工质量": round(leader_quality(g, by_attendance), 1),
            "固定人数": sum(m.fixed_group is not None for m in g),
            "同组心愿": str(len(together_pairs(g))),  # 和合计行的 "3 / 5" 同为文字，避免混合类型
            "不同组冲突": len(apart_pairs(g)),
            "已完成": "✓" if i in closed else "",
        })

    everyone = [m for g in groups for m in g]
    n = len(groups)
    rows.append({
        "组": "全体平均（目标）",
        "人数": round(global_stats["size_per_group"], 1),
        "预计出席": round(global_stats["expected_per_group"], 2),
        **{col: round(100 * global_stats[attr]) for col, attr in RATIO_COLUMNS.items()},
        "查经同工": round(global_stats["bible_leaders_per_group"], 1),
        "到场同工": round(global_stats["leaders_present_per_group"], 2),
        "核心同工": round(sum(m.is_core for m in everyone) / n, 1),
        "同工质量": round(global_stats["leader_quality_per_group"], 1),
        "固定人数": sum(m.fixed_group is not None for m in everyone),
        "同组心愿": f"{sum(len(together_pairs(g)) for g in groups)}"
                    f" / {len(together_pairs(everyone))}",
        "不同组冲突": sum(len(apart_pairs(g)) for g in groups),
        "已完成": "",
    })
    return pd.DataFrame(rows)


def style_overview(df, global_stats, cfg, highlight_css=HIGHLIGHT):
    """超出容忍度的比例、不足最低人数的查经同工、没有核心同工、不同组冲突 → 标红"""
    groups_only = df.index[:-1]

    def highlight(col):
        out = [""] * len(col)
        for idx in groups_only:
            v = col[idx]
            if col.name in RATIO_COLUMNS:
                attr = RATIO_COLUMNS[col.name]
                bad = abs(v / 100 - global_stats[attr]) > cfg["tolerance"][attr]
            elif col.name == "查经同工":
                bad = v < cfg["min_bible_leaders_per_group"]
            elif col.name == "核心同工":
                bad = v < 1
            elif col.name == "不同组冲突":
                bad = v > 0
            else:
                bad = False
            out[idx] = highlight_css if bad else ""
        return out

    return (
        df.style
        .apply(highlight, subset=[*RATIO_COLUMNS, "查经同工", "核心同工", "不同组冲突"])
        .format(lambda v: f"{v:g}" if isinstance(v, float) else v)  # 10.0 → 10，4.33 → 4.33
    )


def _role(m):
    if m.is_core:
        return "核心同工"
    if m.is_bible_leader:
        return "查经同工"
    return "成员"


def pin_table(members):
    """上传后可编辑的固定分组表；「组」为 AUTO = 系统安排"""
    return pd.DataFrame({
        "姓名": [m.name for m in members],
        "角色": [_role(m) for m in members],
        "性别": [m.gender for m in members],
        "组": [AUTO if m.fixed_group is None else str(m.fixed_group) for m in members],
    })


def member_table(group, groups):
    """一组成员明细；同组心愿里不在本组的人会标出在第几组，希望不同组却同组的人标 ⚠️"""
    everyone = [m for g in groups for m in g]
    partners = partner_map(everyone)
    apart = partner_map(everyone, APART)
    group_of = {m.name: i + 1 for i, g in enumerate(groups) for m in g}
    here = {m.name for m in group}

    rows = []
    for m in sorted(group, key=lambda m: (not m.is_core, not m.is_bible_leader)):
        wishes = [
            p if p in here else f"⚠️ {p} 在第 {group_of[p]} 组"
            for p in sorted(partners[m.name])
        ]
        rows.append({
            "姓名": m.name,
            "角色": _role(m),
            "性别": m.gender,
            "已婚": "✓" if m.married else "",
            "基督徒": "✓" if m.christian else "",
            "出席": m.attendance,
            "固定": "📌" if m.fixed_group is not None else "",
            "配偶": m.spouse_name if m.spouse_name in here else "",
            "同组心愿": "、".join(wishes),
            "不同组": "、".join(
                f"⚠️ {p} 同组" if p in here else p for p in sorted(apart[m.name])
            ),
        })
    return pd.DataFrame(rows)
