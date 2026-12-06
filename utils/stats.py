from grouping.scorer import leader_points


def compute_global_stats(members, num_groups):
    total_attendance = sum(m.attendance for m in members)

    def ratio(attr):
        return sum(getattr(m, attr) for m in members) / len(members)

    return {
        "expected_per_group": total_attendance / num_groups,
        "married": ratio("married"),
        "christian": ratio("christian"),
        "gender": sum(m.gender == "M" for m in members) / len(members),
        "bible_leaders_per_group":
            sum(m.is_bible_leader for m in members) / num_groups,
        "leader_quality_per_group":
            sum(leader_points(m) for m in members) / num_groups,
    }
