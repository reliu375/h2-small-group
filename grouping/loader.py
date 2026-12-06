import re
import pandas as pd
from grouping.models import Member

REQUIRED_COLUMNS = [
    "name", "is_core", "is_bible_leader",
    "experience", "attendance", "gender", "married", "christian"
]

TRUE_VALUES = {"true", "yes", "y", "1", "t", "是", "对"}
FALSE_VALUES = {"false", "no", "n", "0", "f", "否", "不是", ""}

def parse_bool(value, column, name):
    if pd.isna(value):
        return False
    if isinstance(value, bool):
        return value
    text = str(value).strip().lower()
    if text.endswith(".0"):  # Excel 里的 1.0 / 0.0
        text = text[:-2]
    if text in TRUE_VALUES:
        return True
    if text in FALSE_VALUES:
        return False
    raise ValueError(f"{name} 的 {column} 列无法识别: {value!r}（请用 TRUE/FALSE 或 是/否）")

def parse_names(value, name):
    if pd.isna(value):
        return []
    parts = re.split(r"[,，]", str(value))
    return [p.strip() for p in parts if p.strip() and p.strip() != name]

def parse_group(value, name):
    if pd.isna(value) or str(value).strip() == "":
        return None
    try:
        number = float(str(value).strip())
    except ValueError:
        raise ValueError(f"{name} 的 group 列无法识别: {value!r}（请填组号 1、2、3… 或留空）")
    if not number.is_integer():
        raise ValueError(f"{name} 的 group 列不是整数: {value!r}")
    return int(number)

def load_members(file) -> list[Member]:
    filename = file.name.lower()

    if filename.endswith(".csv"):
        df = pd.read_csv(file)
    elif filename.endswith(".xlsx"):
        df = pd.read_excel(file)
    else:
        raise ValueError("仅支持 CSV 或 Excel (.xlsx) 文件")

    missing = set(REQUIRED_COLUMNS) - set(df.columns)
    if missing:
        raise ValueError(
            f"名单缺少这些列: {', '.join(sorted(missing))}（列名要和说明里的完全一致，"
            f"现有的列: {', '.join(map(str, df.columns))}）"
        )

    members = []
    for _, r in df.iterrows():
        name = str(r["name"]).strip()
        spouse = r["spouse_name"] if "spouse_name" in r else ""
        members.append(Member(
            name=name,
            is_core=parse_bool(r["is_core"], "is_core", name),
            is_bible_leader=parse_bool(r["is_bible_leader"], "is_bible_leader", name),
            experience=str(r["experience"]).lower(),
            attendance=float(r["attendance"]),
            gender=str(r["gender"]).upper(),
            married=parse_bool(r["married"], "married", name),
            christian=parse_bool(r["christian"], "christian", name),
            spouse_name="" if pd.isna(spouse) else str(spouse).strip(),
            together_with=parse_names(r["together_with"], name) if "together_with" in r else [],
            apart_from=parse_names(r["apart_from"], name) if "apart_from" in r else [],
            fixed_group=parse_group(r["group"], name) if "group" in r else None,
        ))
    return members
