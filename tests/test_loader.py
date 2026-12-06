import pytest

from grouping.loader import (
    load_members, parse_attendance, parse_bool, parse_experience, parse_gender,
    parse_group, parse_names,
)
from tests.conftest import HEADER, csv_file


@pytest.mark.parametrize("value, expected", [
    (True, True), ("TRUE", True), ("是", True), ("1.0", True), (1, True),
    ("false", False), ("否", False), (0, False), (float("nan"), False), ("", False),
])
def test_parse_bool(value, expected):
    assert parse_bool(value, "married", "张三") is expected


def test_parse_bool_rejects_unknown_value():
    with pytest.raises(ValueError, match="张三 的 married"):
        parse_bool("maybe", "married", "张三")


@pytest.mark.parametrize("value, expected", [
    ("M", "M"), ("m", "M"), ("男", "M"), ("Male", "M"), (" F ", "F"), ("女", "F"), ("female", "F"),
])
def test_parse_gender(value, expected):
    assert parse_gender(value, "张三") == expected


@pytest.mark.parametrize("value", ["X", "", float("nan")])
def test_parse_gender_rejects_unknown_value(value):
    with pytest.raises(ValueError, match="gender"):
        parse_gender(value, "张三")


@pytest.mark.parametrize("value, expected", [
    ("Senior ", "senior"), ("MID", "mid"), ("", "none"), (float("nan"), "none"),
])
def test_parse_experience(value, expected):
    assert parse_experience(value, "张三") == expected


def test_parse_experience_rejects_unknown_value():
    with pytest.raises(ValueError, match="experience"):
        parse_experience("expert", "张三")


@pytest.mark.parametrize("value, expected", [(1, 1.0), ("0.75", 0.75), ("50%", 0.5), (0, 0.0)])
def test_parse_attendance(value, expected):
    assert parse_attendance(value, "张三") == expected


@pytest.mark.parametrize("value", [float("nan"), "", "大概", 1.5, -0.1])
def test_parse_attendance_rejects_blank_text_and_out_of_range(value):
    with pytest.raises(ValueError, match="张三 的 attendance"):
        parse_attendance(value, "张三")


def test_parse_names_splits_on_both_commas_and_drops_self():
    assert parse_names("王五, 赵六，张三,,", "张三") == ["王五", "赵六"]
    assert parse_names(float("nan"), "张三") == []


@pytest.mark.parametrize("value, expected", [("", None), (float("nan"), None), (2, 2), ("3.0", 3)])
def test_parse_group(value, expected):
    assert parse_group(value, "张三") == expected


@pytest.mark.parametrize("value", ["二", 2.5])
def test_parse_group_rejects_non_integers(value):
    with pytest.raises(ValueError, match="group"):
        parse_group(value, "张三")


def test_load_members_reads_optional_columns_and_skips_blank_rows():
    text = (
        " name ,is_core,is_bible_leader,experience,attendance,gender,married,christian,"
        "spouse_name,together_with,apart_from,group\n"
        "张三,是,是,senior,1,男,是,是,李四,王五,赵六,2\n"
        ",,,,,,,,,,,\n"
        "李四,否,否,,0.5,女,是,否,张三,,,\n"
    )
    a, b = load_members(csv_file(text))
    assert (a.name, a.gender, a.experience, a.spouse_name) == ("张三", "M", "senior", "李四")
    assert (a.together_with, a.apart_from, a.fixed_group) == (["王五"], ["赵六"], 2)
    assert (b.name, b.gender, b.experience, b.fixed_group) == ("李四", "F", "none", None)


def test_load_members_rejects_empty_roster():
    with pytest.raises(ValueError, match="没有任何人"):
        load_members(csv_file(HEADER + "\n"))


def test_load_members_lists_missing_columns():
    with pytest.raises(ValueError, match="attendance"):
        load_members(csv_file("name,is_core,is_bible_leader,experience,gender,married,christian\n"))


def test_load_members_rejects_blank_attendance():
    with pytest.raises(ValueError, match="张三 的 attendance"):
        load_members(csv_file(HEADER + "\n张三,是,是,mid,,M,是,是\n"))
