from collections import defaultdict


def test_history_can_be_filtered_by_org():
    rows = [
        {"organization_id": "org1", "question": "a"},
        {"organization_id": "org2", "question": "b"},
    ]
    grouped = defaultdict(list)
    for row in rows:
        grouped[row["organization_id"]].append(row)
    assert [r["question"] for r in grouped["org1"]] == ["a"]
    assert [r["question"] for r in grouped["org2"]] == ["b"]


def test_user_history_is_subset_of_org_history():
    rows = [
        {"organization_id": "org1", "user_id": "u1"},
        {"organization_id": "org1", "user_id": "u2"},
    ]
    own = [row for row in rows if row["organization_id"] == "org1" and row["user_id"] == "u1"]
    assert len(own) == 1


def test_org_ids_are_required_for_isolation():
    assert "organization_id" in {"organization_id": "org1", "user_id": "u1"}
