import pandas as pd

from mmx_tool.pipelines.data_engineering.node import prepare_model_input_data


def test_prepare_model_input_data_raises_for_missing_must_have_features():
    raw = pd.DataFrame({"npi": ["A"], "month": ["2025-01-01"], "sales": [1.0], "calls": [2.0]})
    params = {
        "column_mapping": {"customer_id": "npi", "month": "month", "target": "sales"},
        "must_have_features": ["customer_id", "month", "target", "segment"],
        "validation": {"require_channel_columns": True},
        "channel_columns": ["calls"],
    }

    try:
        prepare_model_input_data(raw, params)
    except ValueError as exc:
        assert "Missing must-have features" in str(exc)
    else:
        raise AssertionError("Expected ValueError for missing must-have features")


def test_prepare_model_input_data_raises_when_no_channels_resolved():
    raw = pd.DataFrame({"npi": ["A"], "month": ["2025-01-01"], "sales": [1.0]})
    params = {
        "column_mapping": {"customer_id": "npi", "month": "month", "target": "sales"},
        "must_have_features": ["customer_id", "month", "target"],
        "validation": {"require_channel_columns": True},
        "channel_columns": [],
    }

    try:
        prepare_model_input_data(raw, params)
    except ValueError as exc:
        assert "No valid channel columns resolved" in str(exc)
    else:
        raise AssertionError("Expected ValueError when no channel columns are available")
