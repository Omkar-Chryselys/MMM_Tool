import numpy as np
import pandas as pd

from mmx_tool.pipelines.feature_engineering.node import adstock


def test_adstock_matches_notebook_horizon_semantics():
    series = pd.Series([10.0, 20.0, 0.0, 30.0])

    result = adstock(series, lam=0.5, months=1)

    expected = np.array([10.0, 25.0, 10.0, 30.0])
    assert np.allclose(result, expected)


def test_adstock_zero_months_keeps_only_current_period():
    series = pd.Series([10.0, 20.0, 0.0, 30.0])

    result = adstock(series, lam=0.5, months=0)

    expected = np.array([10.0, 20.0, 0.0, 30.0])
    assert np.allclose(result, expected)
