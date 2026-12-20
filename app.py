import io
import json
from pathlib import Path

import pandas as pd
import streamlit as st
import yaml

from grouping.cloud import CloudError, fetch_shared_file
from grouping.constraints import check_result, validate_input
from grouping.exporter import export_excel
from grouping.initializer import initial_assignment
from grouping.loader import load_members
from grouping.optimizer import optimize
from grouping.relations import apart_pairs, together_pairs
from grouping.report import AUTO, member_table, overview_table, pin_table, style_overview
from utils.stats import compute_global_stats

CONFIG_PATH = Path(__file__).parent / "config" / "default.yaml"
MAX_GROUPS = 12
# 组号选项固定为 1..MAX_GROUPS：选项随小组数量变化会让控件重置、丢掉已做的选择
GROUP_OPTIONS = list(range(1, MAX_GROUPS + 1))
WEIGHT_LABELS = {
    "attendance": "预计出席人数均衡",
    "size": "名单人数均衡",
    "gender": "男女比例均衡",
    "married": "已婚比例均衡",
    "christian": "基督徒比例均衡",
    "bible_leaders": "查经同工人数均衡",
    "leader_quality": "同工质量均衡",
    "spouse_bonus": "夫妻同组",
    "together": "同组心愿",
    "apart": "不同组心愿",
}
HEAVY_WEIGHTS = {"together", "apart"}  # 这两项滑块上限更高


# ---------- 名单来源 ----------

def load_roster():
    """返回 (名单文件对象, source_id)；还没有名单时为 (None, None)。

    source_id 在换了名单或重新读取后会变，用来清掉旧结果和旧的固定分组。
    """
    source = st.radio("名单来源", ["上传文件", "云端链接（Google 表格 / OneDrive）"], horizontal=True)
    if source == "上传文件":
        uploaded = st.file_uploader("上传成员名单（Excel 或 CSV）", type=["xlsx", "csv"])
        if not uploaded:
            return None, None
        uploaded.seek(0)
        return uploaded, uploaded.file_id
    return _read_cloud_link()


def _read_cloud_link():
    link = st.text_input(
        "共享链接",
        placeholder="https://docs.google.com/spreadsheets/d/…  或  https://1drv.ms/…",
    ).strip()
    st.caption(
        "文件要共享为「知道链接的任何人都可查看」。注意：拿到这个链接的人都能看到名单内容。"
        "Google 表格链接里带了某个工作表（#gid=…）就读那一张，否则读第一张。"
    )
    refresh = st.button("🔄 重新读取", disabled=not link, help="表格改过之后点这里取最新内容")
    if not link:
        return None, None

    cloud = st.session_state.get("cloud")
    if refresh or not cloud or cloud["link"] != link:
        fetch_no = st.session_state.get("fetch_no", 0) + 1  # 每次读取都不同，即使在同一秒内
        st.session_state["fetch_no"] = fetch_no
        try:
            with st.spinner("正在读取…"):
                f = fetch_shared_file(link)
            cloud = {"link": link, "data": f.getvalue(), "name": f.name, "fetch_no": fetch_no,
                     "fetched_at": pd.Timestamp.now().strftime("%H:%M:%S")}
        except CloudError as e:
            cloud = {"link": link, "error": str(e)}
        st.session_state["cloud"] = cloud

    if "error" in cloud:
        st.error(f"❌ {cloud['error']}")
        return None, None
    st.success(f"✅ 已读取（{cloud['fetched_at']}）")
    roster = io.BytesIO(cloud["data"])
    roster.name = cloud["name"]
    return roster, f"{link}#{cloud['fetch_no']}"


# ---------- 设置 ----------

def settings_panel():
    """返回 (小组数量, cfg, 随机种子)"""
    num_groups = st.slider("小组数量", 2, MAX_GROUPS, 6)

    cfg = yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8"))
    cfg["min_bible_leaders_per_group"] = st.number_input(
        "每组最少查经同工", min_value=1, value=cfg["min_bible_leaders_per_group"]
    )
    cfg["max_size_diff"] = st.number_input(
        "每组人数可偏离平均（± 人）", min_value=0, max_value=5, value=cfg["max_size_diff"],
        help="0 = 每组人数完全平均；1 = 平均 14 人时可以是 13–15 人，由系统按预计出席等因素决定",
    )
    cfg["balance_by_attendance"] = st.toggle(
        "比例按预计出席计算", value=cfg["balance_by_attendance"],
        help="开：男女 / 已婚 / 基督徒比例和同工人数按一次聚会里预计到场的人来算（常来的人分量重）；"
             "关：按名单上的人头算",
    )
    seed = st.number_input(
        "随机种子", min_value=0, value=1, step=1,
        help="设置和种子都不变，生成的结果就不变；换一个数字可以得到另一种分法",
    )

    st.subheader("🎚️ 权重设置")
    for key in cfg["weights"]:
        cfg["weights"][key] = st.slider(
            WEIGHT_LABELS.get(key, key), 0.0, 10.0 if key in HEAVY_WEIGHTS else 3.0,
            cfg["weights"][key], key=f"weight_{key}", help=f"配置项 {key}",
        )
    return num_groups, cfg, int(seed)


# ---------- 已有分组 ----------

def edit_pins(members, source_id, num_groups):
    """显示并编辑固定在各组的人（直接改 members[i].fixed_group），返回已完成的组"""
    pins = st.session_state.get("pins")
    if not pins or pins.get("source_id") != source_id:
        pins = st.session_state["pins"] = {"source_id": source_id, "version": 0, "cleared": False}
    if pins["cleared"]:
        for m in members:
            m.fixed_group = None

    def clear_pins():
        pins["version"] += 1  # 换一个 key，让表格从头开始
        pins["cleared"] = True

    st.subheader("📌 已有分组")
    st.caption("在「组」列选组号，就把这个人固定在该组；选「自动」由系统安排。文件里的 group 列已自动填入。")
    left, right = st.columns([3, 2])
    with left:
        edited = st.data_editor(
            pin_table(members),
            key=f"pins_{source_id}_{pins['version']}",
            hide_index=True,
            width="stretch",
            height=400,
            disabled=["姓名", "角色", "性别"],
            column_config={
                "组": st.column_config.SelectboxColumn(
                    "组", options=[AUTO] + [str(g) for g in GROUP_OPTIONS]
                ),
            },
        )
        st.button("清空所有固定", on_click=clear_pins)
    for m, g in zip(members, edited["组"]):
        m.fixed_group = None if pd.isna(g) or g in ("", AUTO) else int(g)

    with right:
        closed = st.multiselect(
            "已完成的组（不再加人）",
            GROUP_OPTIONS,
            key=f"closed_{source_id}",
            help="只保留固定在这些组的人，系统不再往里加人",
        )
        for g in range(1, num_groups + 1):
            names = [m.name for m in members if m.fixed_group == g]
            label = f"**第 {g} 组**" + ("（已完成）" if g in closed else "")
            st.markdown(f"{label}：{'、'.join(names)}（{len(names)} 人）" if names else f"{label}：—")
        free = sum(m.fixed_group is None for m in members)
        st.markdown(f"**待系统安排**：{free} 人")
    return closed


# ---------- 分组与结果 ----------

def run_grouping(members, num_groups, cfg, closed, seed):
    global_stats = compute_global_stats(members, num_groups, cfg["balance_by_attendance"])
    groups = initial_assignment(members, num_groups, closed)
    groups = optimize(groups, global_stats, cfg, closed, seed=seed)

    excel = io.BytesIO()
    export_excel(groups, excel, global_stats, cfg, closed)
    return {
        "groups": groups,
        "global_stats": global_stats,
        "cfg": cfg,
        "closed": closed,
        "warnings": check_result(groups, cfg),
        "excel": excel.getvalue(),
    }


def render_results(result):
    groups = result["groups"]
    everyone = [m for g in groups for m in g]
    pinned = sum(m.fixed_group is not None for m in everyone)
    met = sum(len(together_pairs(g)) for g in groups)
    clashes = sum(len(apart_pairs(g)) for g in groups)

    st.subheader("📊 分组结果")
    c1, c2, c3, c4, c5, c6 = st.columns(6)
    c1.metric("小组", len(groups))
    c2.metric("固定（📌）", pinned)
    c3.metric("系统安排", len(everyone) - pinned)
    c4.metric("同组心愿满足", f"{met} / {len(together_pairs(everyone))}")
    c5.metric("不同组冲突", clashes)
    c6.metric("提醒", len(result["warnings"]))

    overview = overview_table(groups, result["global_stats"], result["closed"])
    st.dataframe(
        style_overview(overview, result["global_stats"], result["cfg"]),
        hide_index=True,
        width="stretch",
    )
    basis = "按预计出席加权（一次聚会里大概的比例）" if result["global_stats"]["by_attendance"] else "按名单人头"
    st.caption(
        f"男% / 已婚% / 基督徒% 和同工质量{basis}。「查经同工」是名单上的人数，「到场同工」是预计每次到场的人数。"
        "标红：比例超出容忍度、查经同工少于最低人数、没有核心同工、或有希望不同组的人在同一组。"
        "最后一行是全体平均，即各组的目标值。"
    )

    tabs = st.tabs([f"第 {i} 组（{len(g)}）" for i, g in enumerate(groups, start=1)])
    for tab, g in zip(tabs, groups):
        with tab:
            st.dataframe(member_table(g, groups), hide_index=True, width="stretch")

    if result["warnings"]:
        with st.expander(f"⚠️ 分组后提醒（{len(result['warnings'])}）"):
            for w in result["warnings"]:
                st.warning(w)

    st.download_button("📥 下载分组结果", result["excel"], file_name="groups.xlsx")


def main():
    st.set_page_config(page_title="Fellowship Grouping Tool", layout="wide")
    st.title("📘 Fellowship Grouping Tool")

    roster, source_id = load_roster()
    st.caption(
        "可选列：**group**（固定组号，留空由系统安排，用于在已有部分分组的基础上补完）· "
        "**together_with** / **apart_from**（希望同组 / 不同组的人，逗号分隔，如 王五,赵六）。"
        "读取后也可以在下方「已有分组」里直接修改。下载的结果可以直接重新上传。"
    )
    num_groups, cfg, seed = settings_panel()

    if roster is None:
        st.session_state.pop("result", None)
        return
    if st.session_state.get("result", {}).get("source_id") != source_id:
        st.session_state.pop("result", None)  # 换了名单 → 清掉旧结果

    try:
        members = load_members(roster)
    except ValueError as e:
        st.error(f"❌ {e}")
        return

    closed = edit_pins(members, source_id, num_groups)

    errors, input_warnings = validate_input(members, num_groups, cfg, closed)
    for e in errors:
        st.error(f"❌ {e}")
    for w in input_warnings:
        st.warning(f"⚠️ {w}")
    if errors:
        return

    # 设置的「指纹」：和上次生成时不同，就提示结果已过时
    settings = json.dumps(
        [num_groups, sorted(closed), cfg, seed, [m.fixed_group for m in members]], sort_keys=True
    )
    if st.button("🚀 生成分组"):
        result = run_grouping(members, num_groups, cfg, closed, seed)
        st.session_state["result"] = {**result, "source_id": source_id, "settings": settings}

    result = st.session_state.get("result")
    if not result:
        return
    if result["settings"] != settings:
        st.info("ℹ️ 设置已更改，下面是上一次的结果，请重新生成")
    render_results(result)


main()
