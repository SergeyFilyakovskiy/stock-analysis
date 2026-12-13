from dataclasses import replace
from decimal import Decimal

import numpy as np

from app.application.services.features import build_features, build_target, training_frame
from tests.fakes.fake_market_client import make_bars


def test_features_have_no_lookahead():
    """Признаки на дату t не меняются при изменении будущих свечей."""
    bars = make_bars(300)
    cutoff = 250
    full = build_features(bars)
    prefix = build_features(bars[: cutoff + 1])
    row_full = full.iloc[cutoff]
    row_prefix = prefix.iloc[-1]
    assert row_full.index.equals(row_prefix.index)
    np.testing.assert_allclose(
        row_full.to_numpy(dtype=float), row_prefix.to_numpy(dtype=float), equal_nan=True
    )


def test_features_change_when_past_changes():
    bars = make_bars(300)
    modified = list(bars)
    modified[240] = replace(modified[240], close=Decimal("999.0000"))
    full = build_features(bars)
    changed = build_features(modified)
    assert not np.allclose(
        full.iloc[250].to_numpy(dtype=float),
        changed.iloc[250].to_numpy(dtype=float),
        equal_nan=True,
    )


def test_target_is_forward_log_return():
    bars = make_bars(280)
    target = build_target(bars, horizon=5)
    index = 200
    expected = np.log(float(bars[index + 5].close) / float(bars[index].close))
    assert abs(float(target.iloc[index]) - expected) < 1e-12
    assert target.iloc[-5:].isna().all()


def test_training_frame_drops_incomplete_rows():
    bars = make_bars(280)
    frame = training_frame(bars, horizon=5)
    assert not frame.isna().any().any()
    assert len(frame) < len(bars)
    assert "target" in frame.columns
    assert "rsi" in frame.columns
    assert "macd" in frame.columns
    assert "bollinger_width" in frame.columns
    assert "relative_volume" in frame.columns
