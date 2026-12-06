import io
import json
import time

import pandas as pd
import streamlit as st
import yaml

from grouping.cloud import CloudError, fetch_shared_file
from grouping.loader import load_members
from grouping.initializer import initial_assignment
from grouping.optimizer import optimize
from grouping.constraints import check_constraints, validate_members
from grouping.exporter import export_excel
from grouping.report import AUTO, member_table, overview_table, pin_table, style_overview
from grouping.scorer import apart_pairs, together_pairs
from utils.stats import compute_global_stats

st.set_page_config(page_title="Fellowship Grouping Tool", layout="wide")
st.title("📘 Fellowship Grouping Tool")

# ---- 名单来源：上传文件，或 Google 表格 / OneDrive 共享链接 ----
# roster: 交给 load_members 的文件对象；source_id: 换了名单（或重新读取）就变，用来清掉旧结果和固定
roster, source_id = None, None
source = st.radio("名单来源", ["上传文件", "云端链接（Google 表格 / OneDrive）"], horizontal=True)
if source == "上传文件":
    uploaded = st.file_uploader("上传成员名单（Excel 或 CSV）", type=["xlsx", "csv"])
    if uploaded:
        uploaded.seek(0)
        roster, source_id = uploaded, uploaded.file_id
else:
    link = st.text_input(
        "共享链接",
        placeholder="https://docs.google.com/spreadsheets/d/…  或  https://1drv.ms/…",
    ).strip()
    st.caption(
        "文件要共享为「知道链接的任何人都可查看」。注意：拿到这个链接的人都能看到名单内容。"
        "Google 表格链接里带了某个工作表（#gid=…）就读那一张，否则读第一张。"
    )
    refresh = st.button("🔄 重新读取", disabled=not link, help="表格改过之后点这里取最新内容")
    cloud = st.session_state.get("cloud")
    if link and (refresh or not cloud or cloud["link"] != link):
        try:
            with st.spinner("正在读取…"):
                f = fetch_shared_file(link)
            cloud = {"link": link, "data": f.getvalue(), "name": f.name,
                     "fetched_at": time.strftime("%H:%M:%S")}
        except CloudError as e:
            cloud = {"link": link, "error": str(e)}
        st.session_state["cloud"] = cloud
    if link and cloud and cloud["link"] == link:
        if "error" in cloud:
            st.error(f"❌ {cloud['error']}")
        else:
            st.success(f"✅ 已读取（{cloud['fetched_at']}）")
            roster = io.BytesIO(cloud["data"])
            roster.name = cloud["name"]
            source_id = f"{link}@{cloud['fetched_at']}"

st.caption(
    "可选列：**group**（固定组号，留空由系统安排，用于在已有部分分组的基础上补完）· "
    "**together_with** / **apart_from**（希望同组 / 不同组的人，逗号分隔，如 王五,赵六）。"
    "读取后也可以在下方「已有分组」里直接修改。下载的结果可以直接重新上传。"
)


MAX_GROUPS = 12
num_groups = st.slider("小组数量", 2, MAX_GROUPS, 6)

with open("config/default.yaml", "r") as f:
    cfg = yaml.safe_load(f)

cfg["min_bible_leaders_per_group"] = st.number_input(
    "每组最少查经同工",
    min_value=1,
    value=cfg["min_bible_leaders_per_group"]
)

st.subheader("🎚️ 权重设置")
for k in cfg["weights"]:
    max_value = 10.0 if k in ("together", "apart") else 3.0
    cfg["weights"][k] = st.slider(k, 0.0, max_value, cfg["weights"][k])

if roster is None:
    st.session_state.pop("result", None)
    st.stop()

# 换了名单 → 清掉旧结果
if st.session_state.get("result", {}).get("source_id") != source_id:
    st.session_state.pop("result", None)

try:
    members = load_members(roster)
except ValueError as e:
    st.error(f"❌ {e}")
    st.stop()

# ---- 已有分组：显示并编辑固定在各组的人 ----
pins = st.session_state.get("pins")
if not pins or pins.get("source_id") != source_id:
    pins = st.session_state["pins"] = {"source_id": source_id, "version": 0, "cleared": False}
if pins["cleared"]:
    for m in members:
        m.fixed_group = None


def clear_pins():
    pins["version"] += 1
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
            # 选项固定为 1..MAX_GROUPS：随小组数量变化会让表格重置、丢掉已做的修改
            "组": st.column_config.SelectboxColumn(
                "组", options=[AUTO] + [str(g) for g in range(1, MAX_GROUPS + 1)]
            ),
        },
    )
    st.button("清空所有固定", on_click=clear_pins)
for i, m in enumerate(members):
    g = edited.loc[i, "组"]
    m.fixed_group = None if pd.isna(g) or g in ("", AUTO) else int(g)

with right:
    closed = st.multiselect(
        "已完成的组（不再加人）",
        list(range(1, num_groups + 1)),
        help="只保留固定在这些组的人，系统不再往里加人",
    )
    for g in range(1, num_groups + 1):
        names = [m.name for m in members if m.fixed_group == g]
        label = f"**第 {g} 组**" + ("（已完成）" if g in closed else "")
        st.markdown(f"{label}：{'、'.join(names)}（{len(names)} 人）" if names else f"{label}：—")
    free = sum(m.fixed_group is None for m in members)
    st.markdown(f"**待系统安排**：{free} 人")

errors, input_warnings = validate_members(members, num_groups, cfg, closed)
for e in errors:
    st.error(f"❌ {e}")
for w in input_warnings:
    st.warning(f"⚠️ {w}")
if errors:
    st.stop()

settings = json.dumps(
    [num_groups, sorted(closed), cfg, [m.fixed_group for m in members]], sort_keys=True
)

if st.button("🚀 生成分组"):
    global_stats = compute_global_stats(members, num_groups)

    groups = initial_assignment(members, num_groups, closed)
    groups = optimize(groups, global_stats, cfg)

    excel = io.BytesIO()
    export_excel(groups, excel, global_stats, cfg, closed)

    st.session_state["result"] = {
        "source_id": source_id,
        "settings": settings,
        "groups": groups,
        "global_stats": global_stats,
        "cfg": cfg,
        "closed": closed,
        "warnings": check_constraints(groups, cfg),
        "excel": excel.getvalue(),
    }

result = st.session_state.get("result")
if not result:
    st.stop()

if result["settings"] != settings:
    st.info("ℹ️ 设置已更改，下面是上一次的结果，请重新生成")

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
st.caption("标红：比例超出容忍度、查经同工少于最低人数、没有核心同工、或有希望不同组的人在同一组。最后一行是全体平均，即各组的目标值。")

tabs = st.tabs([f"第 {i+1} 组（{len(g)}）" for i, g in enumerate(groups)])
for tab, g in zip(tabs, groups):
    with tab:
        st.dataframe(member_table(g, groups), hide_index=True, width="stretch")

if result["warnings"]:
    with st.expander(f"⚠️ 分组后提醒（{len(result['warnings'])}）"):
        for w in result["warnings"]:
            st.warning(w)

st.download_button(
    "📥 下载分组结果",
    result["excel"],
    file_name="groups.xlsx",
)
