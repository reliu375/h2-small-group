import io

import pandas as pd

from grouping.exporter import export_excel
from grouping.loader import load_members
from tests.conftest import make_roster
from tests.test_grouping import run
from utils.stats import compute_global_stats


def test_export_can_be_uploaded_again_without_moving_anyone(cfg):
    members = make_roster()
    members[3].together_with = ["P04", "P05"]
    members[6].apart_from = ["P07"]
    groups = run(members, 6, cfg)

    buffer = io.BytesIO()
    export_excel(groups, buffer, compute_global_stats(members, 6), cfg)
    buffer.seek(0)
    buffer.name = "groups.xlsx"
    reloaded = {m.name: m for m in load_members(buffer)}

    for i, g in enumerate(groups, start=1):
        for m in g:
            again = reloaded[m.name]
            assert again.fixed_group == i
            assert (again.together_with, again.apart_from) == (m.together_with, m.apart_from)
            assert (again.gender, again.experience, again.attendance) == (m.gender, m.experience, m.attendance)

    sheets = pd.ExcelFile(io.BytesIO(buffer.getvalue())).sheet_names
    assert sheets == ["全部"] + [f"Group_{i}" for i in range(1, 7)] + ["概览"]


def test_overview_columns_have_one_type_each(cfg):
    """混合类型的列（数字和文字混在一起）在网页表格里会报 ArrowInvalid"""
    from grouping.report import overview_table
    import pyarrow as pa

    members = make_roster()
    members[3].together_with = ["P04"]
    groups = run(members, 6, cfg)
    pa.Table.from_pandas(overview_table(groups, compute_global_stats(members, 6)))
