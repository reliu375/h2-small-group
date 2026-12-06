import re

import pandas as pd

from grouping.models import Member

REQUIRED_COLUMNS = [
    "name", "is_core", "is_bible_leader",
    "experience", "attendance", "gender", "married", "christian",
]

TRUE_VALUES = {"true", "yes", "y", "1", "t", "是", "对"}
FALSE_VALUES = {"false", "no", "n", "0", "f", "否", "不是", ""}
GENDER_VALUES = {"m": "M", "male": "M", "男": "M", "f": "F", "female": "F", "女": "F"}
EXPERIENCE_VALUES = {"senior", "mid", "new", "none"}


def _is_blank(value) -> bool:
    return pd.isna(value) or str(value).strip() == ""


def parse_bool(value, column: str, name: str) -> bool:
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


def parse_gender(value, name: str) -> str:
    gender = GENDER_VALUES.get(str(value).strip().lower()) if not pd.isna(value) else None
    if gender is None:
        raise ValueError(f"{name} 的 gender 列无法识别: {value!r}（请填 M/F 或 男/女）")
    return gender


def parse_experience(value, name: str) -> str:
    if _is_blank(value):
        return "none"
    text = str(value).strip().lower()
    if text not in EXPERIENCE_VALUES:
        raise ValueError(
            f"{name} 的 experience 列无法识别: {value!r}"
            f"（请填 {' / '.join(sorted(EXPERIENCE_VALUES))}，或留空）"
        )
    return text


def parse_attendance(value, name: str) -> float:
    if _is_blank(value):
        raise ValueError(f"{name} 的 attendance 列是空的（请填 0 到 1 之间的出席率，如 0.75）")
    text = str(value).strip()
    try:
        number = float(text[:-1]) / 100 if text.endswith("%") else float(text)
    except ValueError:
        raise ValueError(f"{name} 的 attendance 列无法识别: {value!r}（请填 0 到 1 之间的出席率，如 0.75）")
    if not 0 <= number <= 1:
        raise ValueError(f"{name} 的 attendance 列超出范围: {value!r}（请填 0 到 1 之间，如 0.75）")
    return number


def parse_names(value, name: str) -> list[str]:
    """逗号分隔的名字（中英文逗号都可以），去掉空白和本人"""
    if pd.isna(value):
        return []
    parts = (p.strip() for p in re.split(r"[,，]", str(value)))
    return [p for p in parts if p and p != name]


def parse_group(value, name: str) -> int | None:
    if _is_blank(value):
        return None
    try:
        number = float(str(value).strip())
    except ValueError:
        raise ValueError(f"{name} 的 group 列无法识别: {value!r}（请填组号 1、2、3… 或留空）")
    if not number.is_integer():
        raise ValueError(f"{name} 的 group 列不是整数: {value!r}")
    return int(number)


def _read_table(file) -> pd.DataFrame:
    filename = file.name.lower()
    if filename.endswith(".csv"):
        df = pd.read_csv(file)
    elif filename.endswith(".xlsx"):
        df = pd.read_excel(file)
    else:
        raise ValueError("仅支持 CSV 或 Excel (.xlsx) 文件")
    df.columns = [str(c).strip() for c in df.columns]  # "name " → "name"
    return df


def load_members(file) -> list[Member]:
    df = _read_table(file)

    missing = set(REQUIRED_COLUMNS) - set(df.columns)
    if missing:
        raise ValueError(
            f"名单缺少这些列: {', '.join(sorted(missing))}（列名要和说明里的完全一致，"
            f"现有的列: {', '.join(df.columns)}）"
        )

    df = df[~df["name"].map(_is_blank)]  # 跳过没有名字的空行
    if df.empty:
        raise ValueError("名单里没有任何人")

    def optional(row, column, parse, default):
        return parse(row[column]) if column in row else default

    members = []
    for _, r in df.iterrows():
        name = str(r["name"]).strip()
        members.append(Member(
            name=name,
            is_core=parse_bool(r["is_core"], "is_core", name),
            is_bible_leader=parse_bool(r["is_bible_leader"], "is_bible_leader", name),
            experience=parse_experience(r["experience"], name),
            attendance=parse_attendance(r["attendance"], name),
            gender=parse_gender(r["gender"], name),
            married=parse_bool(r["married"], "married", name),
            christian=parse_bool(r["christian"], "christian", name),
            spouse_name=optional(r, "spouse_name", lambda v: "" if _is_blank(v) else str(v).strip(), ""),
            together_with=optional(r, "together_with", lambda v: parse_names(v, name), []),
            apart_from=optional(r, "apart_from", lambda v: parse_names(v, name), []),
            fixed_group=optional(r, "group", lambda v: parse_group(v, name), None),
        ))
    return members
