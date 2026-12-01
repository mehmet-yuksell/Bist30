"""bluetsman.py (Bluetsman v2) için testler. Beklenen değerler Pine Script tanımlarından elle hesaplanmıştır."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import bluetsman
from bluetsman import (
    _position_machine,
    bars_since,
    compute,
    crossover,
    crossunder,
    dmi,
    rma,
    scale,
    supertrend,
    true_range,
)


def _ohlcv(close: np.ndarray, volume: np.ndarray | None = None) -> pd.DataFrame:
    idx = pd.bdate_range("2025-01-01", periods=len(close))
    close = pd.Series(close, index=idx, dtype=float)
    return pd.DataFrame(
        {
            "Open": close.shift(1).fillna(close.iloc[0]),
            "High": close * 1.01,
            "Low": close * 0.99,
            "Close": close,
            "Volume": volume if volume is not None else np.full(len(close), 1_000_000.0),
        },
        index=idx,
    )


def _reversal_df() -> pd.DataFrame:
    """120 gün düşüş, ardından 40 gün güçlü ve artan hacimli yükseliş."""
    down = np.linspace(100, 70, 120)
    up = 70 * 1.03 ** np.arange(1, 41)
    volume = np.concatenate([np.full(120, 1_000_000.0), 1_000_000.0 * 1.1 ** np.arange(1, 41)])
    return _ohlcv(np.concatenate([down, up]), volume)


def _random_walk(n: int = 600, seed: int = 7) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    close = 50 * np.exp(np.cumsum(rng.normal(0.0005, 0.02, n)))
    return _ohlcv(close, rng.uniform(5e5, 2e6, n))


# ---------------------------------------------------------------------------
# Pine fonksiyonlarının karşılıkları
# ---------------------------------------------------------------------------

def test_scale_maps_low_high_and_clips():
    s = scale(pd.Series([0.0, 5.0, 10.0, 20.0, -3.0, np.nan]), 0, 10)
    assert s.tolist() == [0.0, 0.5, 1.0, 1.0, 0.0, 0.0]   # NaN → 0 (Pine'da olcekle(na) = 0)
    assert scale(pd.Series([5.0]), 10, 10).tolist() == [0.0]


def test_rma_seeds_with_sma_then_wilder():
    s = pd.Series([1.0, 2.0, 3.0, 4.0, 5.0])
    out = rma(s, 3)
    assert out.iloc[:2].isna().all()
    assert out.iloc[2] == pytest.approx(2.0)                   # (1+2+3)/3
    assert out.iloc[3] == pytest.approx(4 / 3 + 2.0 * 2 / 3)   # alpha=1/3
    assert out.iloc[4] == pytest.approx(5 / 3 + out.iloc[3] * 2 / 3)


def test_rma_skips_leading_nan():
    out = rma(pd.Series([np.nan, 2.0, 4.0, 6.0]), 2)
    assert np.isnan(out.iloc[1])
    assert out.iloc[2] == pytest.approx(3.0)
    assert out.iloc[3] == pytest.approx(0.5 * 6 + 0.5 * 3)


def test_true_range_first_bar():
    df = _ohlcv(np.array([10.0, 11.0, 9.0]))
    assert np.isnan(true_range(df).iloc[0])
    assert true_range(df, handle_na=True).iloc[0] == pytest.approx(df["High"].iloc[0] - df["Low"].iloc[0])
    # 2. bar: max(H-L, |H-C1|, |L-C1|)
    h, l, c1 = df["High"].iloc[1], df["Low"].iloc[1], df["Close"].iloc[0]
    assert true_range(df).iloc[1] == pytest.approx(max(h - l, abs(h - c1), abs(l - c1)))


def test_bars_since():
    out = bars_since(pd.Series([False, True, False, False, True, False]))
    assert np.isnan(out.iloc[0])
    assert out.iloc[1:].tolist() == [0, 1, 2, 0, 1]


def test_cross_uses_or_equal_on_previous_bar():
    a = pd.Series([1.0, 2.0, 3.0, 2.0])
    b = pd.Series([2.0, 2.0, 2.0, 2.0])
    assert crossover(a, b).tolist() == [False, False, True, False]    # önceki bar a == b de sayılır
    assert crossunder(a, b).tolist() == [False, False, False, False]  # 2.0 < 2.0 değil
    assert crossunder(pd.Series([3.0, 1.0]), pd.Series([2.0, 2.0])).tolist() == [False, True]


def test_dmi_direction_follows_trend():
    up = _ohlcv(np.linspace(50, 100, 120))
    plus, minus, adx = dmi(up)
    assert plus.iloc[-1] > minus.iloc[-1] and adx.iloc[-1] > 40
    down = _ohlcv(np.linspace(100, 50, 120))
    plus, minus, adx = dmi(down)
    assert minus.iloc[-1] > plus.iloc[-1] and adx.iloc[-1] > 40
    assert adx.iloc[:20].isna().all()   # DI'lar 14, ADX 14 mumla ısınır


def test_supertrend_direction_and_ratchet():
    up = _ohlcv(np.linspace(50, 100, 120))
    line, direction = supertrend(up, 3.0, 10)
    assert direction.iloc[0] == 1                          # ilk bar (ATR yok): düşüş varsayılır
    assert direction.iloc[-1] == -1                        # yükselişte −1
    tail = line.iloc[-60:]
    assert (tail.diff().dropna() >= 0).all()               # yükselişte alt bant geri gelmez
    assert (tail <= up["Low"].iloc[-60:]).all()
    down = _ohlcv(np.linspace(100, 50, 120))
    assert supertrend(down, 3.0, 10)[1].iloc[-1] == 1


# ---------------------------------------------------------------------------
# Skorlar
# ---------------------------------------------------------------------------

def test_weights_sum_to_100():
    assert sum(bluetsman.MAX_POINTS.values()) == 100
    assert sum(bluetsman.SELL_POINTS.values()) == 100


def test_component_points_add_up_to_score_and_stay_in_range():
    out = compute(_random_walk())
    for prefix, score, weights in (("", "score", bluetsman.MAX_POINTS), ("s_", "s_sell_score", bluetsman.SELL_POINTS)):
        points = out[[f"{prefix}p_{c}" for c in bluetsman.COMPONENTS]].sum(axis=1)
        assert (points - out[score]).abs().max() < 1e-9
        assert out[score].between(0, 100).all()
        for c in bluetsman.COMPONENTS:
            assert out[f"{prefix}f_{c}"].between(0, 1).all()
            assert (out[f"{prefix}p_{c}"] == out[f"{prefix}f_{c}"] * weights[c]).all()


def test_rsi_overbought_halves_rsi_points():
    out = compute(_random_walk(900, seed=11))
    yuksek = out["rsi_value"] >= bluetsman.RSI_OVERBOUGHT
    assert yuksek.any()
    assert (out.loc[yuksek, "f_rsi"] == 0.5).all()
    tam = (out["rsi_value"] >= bluetsman.RSI_FULL) & ~yuksek
    assert (out.loc[tam, "f_rsi"] == 1.0).all()


def test_sell_score_ignores_bullish_signs():
    out = compute(_ohlcv(np.linspace(50, 100, 150)))
    son = out.iloc[-1]
    # Kesintisiz yükselişte satış tarafındaki düşüş teyitleri sıfır puan alır
    for c in ("trend", "momentum", "price", "volume"):
        assert son[f"s_f_{c}"] == 0.0
    assert son["s_sell_score"] < bluetsman.MIN_SCORE


# ---------------------------------------------------------------------------
# Sinyaller ve pozisyon
# ---------------------------------------------------------------------------

def test_reversal_produces_buy_signal_on_cross_with_score():
    df = _reversal_df()
    out = compute(df)
    alimlar = out.index[out["buy_signal"]]
    assert len(alimlar) >= 1
    ilk = out.loc[alimlar[0]]
    assert ilk["ema_cross"] and ilk["score"] >= bluetsman.MIN_SCORE
    assert ilk["pozisyonda"] and ilk["alis_fiyati"] == df.loc[alimlar[0], "Close"]


def test_no_buy_in_steady_downtrend():
    out = compute(_ohlcv(np.linspace(100, 50, 200)))
    assert not out["buy_signal"].any()
    assert not out["pozisyonda"].any()
    assert not out["s_sell_signal"].any()   # pozisyon yokken satış sinyali çıkmaz


def test_buy_signal_requires_cross_and_score():
    out = compute(_random_walk(1500, seed=5))
    assert (out["buy_raw"] == (out["ema_cross"] & (out["score"] >= bluetsman.MIN_SCORE))).all()
    assert (out["buy_signal"] <= out["buy_raw"]).all()   # gösterilen alım ham alımın alt kümesi


def _machine(n: int, buys=(), sells=(), scores=None, closes=None, atr=1.0) -> pd.DataFrame:
    idx = pd.RangeIndex(n)
    close = pd.Series(closes if closes is not None else [100.0] * n, index=idx, dtype=float)
    buy = pd.Series([i in buys for i in range(n)], index=idx)
    sell = pd.Series([i in sells for i in range(n)], index=idx)
    score = pd.Series(scores if scores is not None else [0.0] * n, index=idx, dtype=float)
    return _position_machine(close, buy, sell, score, pd.Series(atr, index=idx, dtype=float))


def test_position_machine_blocks_repeat_buys_and_partial_kar_al():
    #                     0     1     2     3     4     5     6     7
    scores =            [0.0, 0.0, 0.0, 60.0, 55.0, 0.0, 75.0, 0.0]
    m = _machine(8, buys=(1, 2, 5, 7), sells=(3, 4, 6), scores=scores)
    assert m["yeni_alim"].tolist() == [False, True, False, False, False, False, False, True]  # 2 ve 5: pozisyondayken
    assert m["yeni_kar_al"].tolist() == [False, False, False, True, False, False, False, False]  # pozisyon başına bir kez
    assert m["yeni_sat"].tolist() == [False] * 6 + [True, False]
    assert m["pozisyonda"].tolist() == [False, True, True, True, True, True, False, True]
    assert m["cikis_kar_zarar"].iloc[6] == pytest.approx(0.0)


def test_position_machine_sells_only_in_position():
    m = _machine(5, sells=(1, 3), scores=[0.0, 80.0, 0.0, 60.0, 0.0])
    assert not m["yeni_sat"].any() and not m["yeni_kar_al"].any()


def test_stop_closes_position_below_entry_minus_two_atr():
    closes = [100.0, 100.0, 99.0, 97.9, 97.0, 96.0]
    m = _machine(6, buys=(1,), closes=closes, atr=1.0)       # stop = 100 − 2 × 1 = 98
    assert m["stop_seviyesi"].iloc[2] == pytest.approx(98.0)
    assert m["yeni_stop"].tolist() == [False, False, False, True, False, False]
    assert m["cikis_kar_zarar"].iloc[3] == pytest.approx((97.9 / 100 - 1) * 100)
    assert m["pozisyonda"].tolist() == [False, True, True, False, False, False]
    assert np.isnan(m["alis_fiyati"].iloc[4])                 # pozisyon kapanınca sıfırlanır


def test_exit_and_new_buy_on_same_bar():
    m = _machine(4, buys=(0, 2), sells=(2,), scores=[0.0, 0.0, 80.0, 0.0], closes=[100.0, 101.0, 102.0, 103.0])
    assert m["yeni_sat"].iloc[2] and m["yeni_alim"].iloc[2]  # önce çıkış, sonra yeni alış
    assert m["alis_fiyati"].iloc[3] == 102.0


def test_compute_position_columns_consistent():
    out = compute(_random_walk(1500, seed=5))
    acik = out["pozisyonda"]
    assert out.loc[acik, "alis_fiyati"].notna().all() and out.loc[~acik, "alis_fiyati"].isna().all()
    assert (out.loc[acik, "stop_seviyesi"] < out.loc[acik, "alis_fiyati"]).all()
    # Satış sinyalleri yalnızca bir önceki barda pozisyon açıkken çıkar
    onceki = acik.shift(1, fill_value=False)
    assert (out["s_sell_signal"] <= onceki).all()
