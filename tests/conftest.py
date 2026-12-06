import io
from pathlib import Path

import pytest
import yaml

from grouping.models import Member

HEADER = "name,is_core,is_bible_leader,experience,attendance,gender,married,christian"


def make_member(name, **overrides):
    fields = dict(
        name=name, is_core=False, is_bible_leader=False, experience="none",
        attendance=1.0, gender="M", married=False, christian=True,
    )
    fields.update(overrides)
    return Member(**fields)


def make_roster(size=36, cores=6, leaders=24):
    """size 人：前 cores 位是核心同工，前 leaders 位是查经同工，男女 / 已婚交替"""
    return [
        make_member(
            f"P{i:02d}",
            is_core=i < cores,
            is_bible_leader=i < leaders,
            experience="senior" if i % 4 == 0 else "mid",
            attendance=[1.0, 0.75, 0.5, 0.25][i % 4],
            gender="M" if i % 2 else "F",
            married=i % 3 == 0,
            christian=i % 5 != 0,
        )
        for i in range(size)
    ]


def csv_file(text, name="roster.csv"):
    f = io.BytesIO(text.encode("utf-8"))
    f.name = name
    return f


@pytest.fixture
def cfg():
    return yaml.safe_load((Path(__file__).parent.parent / "config" / "default.yaml").read_text())
