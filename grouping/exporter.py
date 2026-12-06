from dataclasses import asdict

import pandas as pd

from grouping.report import HIGHLIGHT_EXCEL, overview_table, style_overview


def _rows(groups):
    rows = []
    for i, g in enumerate(groups):
        for m in g:
            row = asdict(m)
            row.pop("fixed_group")
            row["together_with"] = ",".join(m.together_with)
            row["apart_from"] = ",".join(m.apart_from)
            rows.append({"group": i + 1, **row})
    return pd.DataFrame(rows)


def export_excel(groups, path, global_stats, cfg, closed=()):
    """第一张表「全部」带 group 列，可以修改后直接重新上传"""
    everyone = _rows(groups)
    with pd.ExcelWriter(path, engine="openpyxl") as writer:
        everyone.to_excel(writer, sheet_name="全部", index=False)
        for i in range(len(groups)):
            everyone[everyone["group"] == i + 1].to_excel(
                writer, sheet_name=f"Group_{i+1}", index=False
            )
        overview = overview_table(groups, global_stats, closed)
        style_overview(overview, global_stats, cfg, HIGHLIGHT_EXCEL).to_excel(
            writer, sheet_name="概览", index=False
        )
