import streamlit as st
import yaml
import tempfile

from grouping.loader import load_members
from grouping.initializer import initial_assignment
from grouping.optimizer import optimize
from grouping.constraints import check_constraints
from grouping.exporter import export_excel
from utils.stats import compute_global_stats

st.set_page_config(page_title="Fellowship Grouping Tool", layout="wide")
st.title("📘 Fellowship Grouping Tool")

uploaded = st.file_uploader(
    "上传成员名单（Excel 或 CSV）",
    type=["xlsx", "csv"]
)


num_groups = st.slider("小组数量", 2, 12, 6)

with open("config/default.yaml", "r") as f:
    cfg = yaml.safe_load(f)

cfg["min_bible_leaders_per_group"] = st.number_input(
    "每组最少查经同工",
    min_value=1,
    value=cfg["min_bible_leaders_per_group"]
)

st.subheader("🎚️ 权重设置")
for k in cfg["weights"]:
    cfg["weights"][k] = st.slider(k, 0.0, 3.0, cfg["weights"][k])

if uploaded and st.button("🚀 生成分组"):
    members = load_members(uploaded)
    global_stats = compute_global_stats(members, num_groups)

    groups = initial_assignment(members, num_groups)
    groups = optimize(groups, global_stats, cfg)

    warnings = check_constraints(groups, cfg)
    for w in warnings:
        st.warning(w)

    with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False) as tmp:
        export_excel(groups, tmp.name)
        st.download_button(
            "📥 下载分组结果",
            open(tmp.name, "rb"),
            file_name="groups.xlsx"
        )
