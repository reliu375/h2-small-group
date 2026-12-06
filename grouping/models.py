from dataclasses import dataclass, field


@dataclass
class Member:
    name: str
    is_core: bool
    is_bible_leader: bool
    experience: str         # 带查经的经验: "senior" / "mid" / "new" / "none"
    attendance: float       # 出席率 0–1，如 1.0 / 0.75 / 0.5 / 0.25
    gender: str             # "M" / "F"
    married: bool
    christian: bool
    spouse_name: str = ""   # 配偶姓名，空 = 无 / 不在名单上
    together_with: list[str] = field(default_factory=list)  # 希望同组的人
    apart_from: list[str] = field(default_factory=list)     # 希望不同组的人
    fixed_group: int | None = None  # 固定在第几组（从 1 开始），None = 系统安排
