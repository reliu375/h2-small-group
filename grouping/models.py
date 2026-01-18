from dataclasses import dataclass

@dataclass
class Member:
    name: str
    is_core: bool
    is_bible_leader: bool
    availability: str       # "high" / "low"
    experience: str         # exp for leading bible study: "senior" / "mid" / "new" / "none"
    attendance: float       # 1.0 / 0.75 / 0.5 / 0.25
    gender: str             # "M" / "F"
    married: bool
    christian: bool
    spouse_name: str = ""   # 新增字段，默认空
