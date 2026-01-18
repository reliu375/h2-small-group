import streamlit as st
import logging


def initial_assignment(members, num_groups):
    groups = [[] for _ in range(num_groups)]

    # 先找核心同工
    core_leaders = [m for m in members if m.is_core]
    other_leaders = [m for m in members if m.is_bible_leader and not m.is_core]
    others = [m for m in members if not m.is_bible_leader]

    # ① 核心同工铺开，保证每组至少 1 位
    if len(core_leaders) < num_groups:
        # 核心同工不足 → 警告
        logging.warning(
            f"⚠️ 核心同工只有 {len(core_leaders)} 位，少于小组数 {num_groups}。无法每组都有核心同工。"
        )

    for i, m in enumerate(core_leaders):
        groups[i % num_groups].append(m)

    # ② 其他查经同工
    for i, m in enumerate(other_leaders):
        groups[i % num_groups].append(m)

    # ③ 普通成员
    for i, m in enumerate(others):
        groups[i % num_groups].append(m)

    return groups
