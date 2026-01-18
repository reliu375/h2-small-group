import pandas as pd
from grouping.models import Member

REQUIRED_COLUMNS = [
    "name", "is_core", "is_bible_leader", "availability",
    "experience", "attendance", "gender", "married", "christian"
]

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
        raise ValueError(f"Missing columns: {missing}")

    members = []
    for _, r in df.iterrows():
        members.append(Member(
            name=str(r["name"]),
            is_core=bool(r["is_core"]),
            is_bible_leader=bool(r["is_bible_leader"]),
            availability=str(r["availability"]).lower(),
            experience=str(r["experience"]).lower(),
            attendance=float(r["attendance"]),
            gender=str(r["gender"]).upper(),
            married=bool(r["married"]),
            christian=bool(r["christian"]),
            spouse_name = str(r["spouse_name"]) if "spouse_name" in r else ""
        ))
    return members
