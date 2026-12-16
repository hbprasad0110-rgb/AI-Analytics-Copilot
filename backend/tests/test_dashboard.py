import main


def test_order_filters_empty():
    where, params = main._order_filters(None, None, "all", None)
    assert where == ""
    assert params == []


def test_order_filters_with_alias():
    where, params = main._order_filters("2026-01-01", None, "shipped", "o")
    assert "o.created_at" in where
    assert "o.status" in where
    assert params == ["2026-01-01", "shipped"]


def test_validate_chart_blocks_missing_columns():
    chart = main._validate_chart({"type": "bar", "x": "missing", "y": "value"}, [{"name": "a", "value": 1}])
    assert chart["type"] == "none"
