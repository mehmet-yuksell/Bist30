"""panel_veri.py için testler: fiyat girdisi, bölünme onarımı, haftalık bar ve sinyal listeleri."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import bluetsman
import panel_veri as pv


def _yahoo_frame(close: np.ndarray, volume: np.ndarray | None = None) -> pd.DataFrame:
    """data.py'nin döndürdüğü biçim: Open/High/Low/Close/Adj Close/Volume, sütun adı 'Price'."""
    idx = pd.bdate_range("2024-01-01", periods=len(close))
    close = pd.Series(close, index=idx, dtype=float)
    df = pd.DataFrame(
        {
            "Open": close.shift(1).fillna(close.iloc[0]),
            "High": close * 1.01,
            "Low": close * 0.99,
            "Close": close,
            "Adj Close": close * 0.9,
            "Volume": volume if volume is not None else np.full(len(close), 1_000_000.0),
        },
        index=idx,
    )
    df.columns.name = "Price"
    return df


def _random_walk(n: int = 400, seed: int = 3) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    close = 50 * np.exp(np.cumsum(rng.normal(0.001, 0.02, n)))
    return _yahoo_frame(close, rng.uniform(5e5, 2e6, n))


# ---------------------------------------------------------------------------
# Girdi ve bölünme onarımı
# ---------------------------------------------------------------------------

def test_input_has_no_dividend_adjustment():
    close = np.linspace(100, 120, 150)
    girdi = pv.girdi(_yahoo_frame(close))
    assert list(girdi.columns) == ["Open", "High", "Low", "Close", "Volume"]
    assert girdi["Close"].to_numpy() == pytest.approx(close)  # Adj Close kullanılmaz (TradingView gibi)


def test_input_drops_bad_rows():
    df = _yahoo_frame(np.linspace(10, 20, 130))
    df.iloc[5, df.columns.get_loc("Volume")] = np.nan
    df.iloc[6, df.columns.get_loc("Open")] = np.nan
    girdi = pv.girdi(df)
    assert len(girdi) == 129  # OHLC eksik satır atılır
    assert girdi["Volume"].iloc[5] == 0.0


def _ohlc_with_jump(ratio: float, n: int = 40, at: int = 20, intraday: float = 0.02) -> pd.DataFrame:
    close = np.full(n, 100.0)
    close[at:] = 100.0 * ratio * (1 + intraday)
    df = _yahoo_frame(close)
    df.iloc[at, df.columns.get_loc("Open")] = 100.0 * ratio
    return df[pv.OHLC + ["Volume"]].astype(float)


def test_split_is_repaired_with_open_gap_ratio():
    df = _ohlc_with_jump(0.5)
    onarilmis, olaylar = pv.bolunme_onar(df)
    assert len(olaylar) == 1 and olaylar[0]["oran"] == pytest.approx(0.5)
    assert onarilmis["Close"].iloc[0] == pytest.approx(50.0)
    assert onarilmis["Volume"].iloc[0] == pytest.approx(2_000_000.0)
    assert onarilmis["Close"].iloc[-1] == pytest.approx(df["Close"].iloc[-1])


def test_real_market_gap_within_limits_is_not_repaired():
    assert pv.bolunme_onar(_ohlc_with_jump(1.20))[1] == []
    assert pv.bolunme_onar(_ohlc_with_jump(0.90, intraday=-0.04))[1] == []


def test_large_upward_gap_is_repaired():
    assert len(pv.bolunme_onar(_ohlc_with_jump(1.7))[1]) == 1


# ---------------------------------------------------------------------------
# Vadeler
# ---------------------------------------------------------------------------

def test_week_completion():
    assert pv.hafta_tamamlandi(pd.Timestamp("2026-11-20"), pd.Timestamp("2026-11-20"))
    assert not pv.hafta_tamamlandi(pd.Timestamp("2026-11-17"), pd.Timestamp("2026-11-20"))
    # Cuma tatil: perşembe son gün, etiket cuma -> pazartesi yeni veri gelene kadar yarım sayılır
    assert not pv.hafta_tamamlandi(pd.Timestamp("2026-11-19"), pd.Timestamp("2026-11-20"))


def test_weekly_bars():
    h = pv.haftalik(pv.girdi(_random_walk(20)))
    assert (h.index.dayofweek == 4).all()  # cuma etiketli
    first_week = pv.girdi(_random_walk(20)).loc[:"2024-01-05"]
    assert h["Open"].iloc[0] == first_week["Open"].iloc[0]
    assert h["High"].iloc[0] == first_week["High"].max()
    assert h["Close"].iloc[0] == first_week["Close"].iloc[-1]
    assert h["Volume"].iloc[0] == first_week["Volume"].sum()


def test_analysis_combines_buy_and_sell_on_both_horizons():
    df = _random_walk(400)
    kisa = pv.analiz(df, pv.KISA)
    orta = pv.analiz(df, pv.ORTA)
    assert len(kisa) == 400 and len(orta) == 80
    assert kisa["score"].equals(bluetsman.compute(pv.girdi(df))["score"])
    assert kisa["s_sell_score"].equals(bluetsman.compute_sell(pv.girdi(df))["sell_score"])
    assert orta["score"].equals(bluetsman.compute(pv.haftalik(pv.girdi(df)))["score"])
    assert pv.analiz(_random_walk(50), pv.KISA) is None  # 60 günden az
    assert pv.analiz(_random_walk(150), pv.ORTA) is None  # 40 haftadan az


# ---------------------------------------------------------------------------
# Sinyal listeleri
# ---------------------------------------------------------------------------

def _sonuc(buy: list[int] = (), kar_al: list[int] = (), sat: list[int] = (), n: int = 12) -> pd.DataFrame:
    idx = pd.bdate_range("2026-11-02", periods=n)
    df = pd.DataFrame({"Close": np.linspace(100, 111, n), "score": 50.0, "buy_signal": False,
                       "s_kar_al": False, "s_sat": False, "s_sell_score": 0.0}, index=idx)
    for i in buy:
        df.iloc[i, df.columns.get_loc("buy_signal")] = True
        df.iloc[i, df.columns.get_loc("score")] = 80.0
    for col, positions, score in (("s_kar_al", kar_al, 45.0), ("s_sat", sat, 66.0)):
        for i in positions:
            df.iloc[i, df.columns.get_loc(col)] = True
            df.iloc[i, df.columns.get_loc("s_sell_score")] = score
    return df


def test_buy_signals_window_and_order():
    s = _sonuc(buy=[1, 8, 11])
    sinyaller = pv.alim_sinyalleri(s, 5)
    assert [x["once"] for x in sinyaller] == [0, 3]  # 1. bar pencere dışında
    assert sinyaller[1]["skor"] == 80.0 and sinyaller[1]["fiyat"] == pytest.approx(108.0)
    assert sinyaller[1]["degisim"] == pytest.approx((111 / 108 - 1) * 100)


def test_sell_signals_types_and_priority():
    s = _sonuc(kar_al=[7, 10], sat=[10])
    sinyaller = pv.satis_sinyalleri(s, 10)
    assert [(x["once"], x["ad"]) for x in sinyaller] == [(1, "SAT"), (4, "KAR AL")]
    assert pv.son_satis(s, 10)["skor"] == 66.0
    assert pv.son_satis(s, 1) is None


def test_open_buy_requires_no_later_sell():
    assert pv.acik_alim(_sonuc(buy=[8]), 6)["once"] == 3
    assert pv.acik_alim(_sonuc(buy=[8], kar_al=[10]), 6) is None  # alımdan sonra KAR AL geldi
    assert pv.acik_alim(_sonuc(buy=[8], sat=[7]), 6)["once"] == 3  # satış alımdan önceydi
    assert pv.acik_alim(_sonuc(buy=[2]), 6) is None  # pencere dışında


def _aday_sonuc(skorlar: list[float], kosul_tamam: bool = True, n: int = 15, eksik: str = "rsi") -> pd.DataFrame:
    idx = pd.bdate_range("2026-11-02", periods=n)
    df = pd.DataFrame({c: kosul_tamam for c in bluetsman.CONDITIONS}, index=idx)
    df["ema_cross"] = False  # kesişim gerekmez
    if not kosul_tamam:
        df[[c for c in bluetsman.CONDITIONS if c != eksik]] = True
    df["score"] = (list(skorlar) + [50.0] * n)[:n]
    df["Open"] = np.linspace(100, 114, n)
    df["Close"] = df["Open"] + 0.5
    return df


def test_candidate_needs_seven_conditions_and_score():
    s = _aday_sonuc([80.0, 69.0, 70.0])
    assert pv.aday_mi(s).tolist()[:3] == [True, False, True]
    assert not pv.aday_mi(_aday_sonuc([90.0], kosul_tamam=False)).iloc[0]  # RSI koşulu eksik


def test_todays_candidates_sorted_by_score():
    son = {"A": _aday_sonuc([0] * 14 + [75.0]), "B": _aday_sonuc([0] * 14 + [88.0]),
           "C": _aday_sonuc([0] * 14 + [95.0], kosul_tamam=False)}
    adaylar = pv.gunun_adaylari(son)
    assert [a["kod"] for a in adaylar] == ["B", "A"]
    assert adaylar[0]["kosul"] == 7 and adaylar[0]["skor"] == 88.0 and adaylar[0]["once"] == 0


def test_candidates_fall_back_to_recent_days():
    # Son iki günde aday yok, 3. gün (2 bar önce) var: o günün adayı gösterilir
    a = _aday_sonuc([0] * 12 + [82.0, 0, 0])
    adaylar = pv.gunun_adaylari({"A": a})
    assert adaylar[0]["once"] == 2 and adaylar[0]["skor"] == 82.0
    assert adaylar[0]["degisim"] == pytest.approx((a["Close"].iloc[-1] / a["Close"].iloc[-3] - 1) * 100)
    # Pencere dışındaysa (3 bar önce) aday yok
    assert pv.gunun_adaylari({"A": _aday_sonuc([0] * 11 + [82.0, 0, 0, 0])}) == []


def test_near_candidates_prefer_uptrend_then_conditions_then_score():
    def son(kosullar: set[str], skor: float, trend: bool = True) -> pd.DataFrame:
        df = _aday_sonuc([skor] * 15, kosul_tamam=False)
        for c in bluetsman.CONDITIONS:
            df[c] = c in kosullar
        for c in ("price_above", "supertrend"):
            df[c] = trend
        df["ema_fast"], df["ema_slow"] = (2.0, 1.0) if trend else (1.0, 2.0)
        return df

    trend = {"price_above", "supertrend"}
    adaylar = pv.yakin_adaylar({
        "A": son(trend | {"rsi"}, 40.0),
        "B": son(trend | {"rsi", "macd"}, 30.0),     # daha çok koşul, daha düşük skor -> önce
        "C": son(trend | {"rsi", "macd"}, 35.0),
        "D": son({"rsi", "macd", "adx", "volume"}, 90.0, trend=False),  # trendi aşağı: dışarıda
    })
    assert [a["kod"] for a in adaylar] == ["C", "B", "A"]
    assert adaylar[0]["yakin"] and adaylar[0]["kosul"] == 4 and adaylar[0]["once"] == 0
    # Trendi yukarı hisse yoksa yine de en az bir aday döner
    assert pv.yakin_adaylar({"D": son({"rsi"}, 90.0, trend=False)})[0]["kod"] == "D"


def test_candidate_history_picks_top_score_and_measures_forward_return():
    a = _aday_sonuc([80.0, 0.0, 0.0])
    b = _aday_sonuc([90.0, 0.0, 75.0])
    b["Close"] = b["Open"] - 1.0  # B'nin her kapanışı açılışın altında
    g = pv.aday_gecmisi({"A": a, "B": b}, horizon=2)
    # 0. gün: B (90) seçilir -> 1. gün açılış 101, 2. gün kapanış 101 -> %0 (artı sayılmaz)
    # 2. gün: B (75) seçilir -> 3. gün açılış 103, 4. gün kapanış 103 -> %0
    assert g["secim"] == 2 and g["arti_pct"] == 0.0
    assert g["ortalama"] == pytest.approx(0.0)
    assert pv.aday_gecmisi({"A": _aday_sonuc([], kosul_tamam=False)})["secim"] == 0


def test_cross_price_makes_emas_equal():
    ema_h, ema_y = 98.0, 100.0
    p = pv.kesisim_fiyati(ema_h, ema_y)
    a_h, a_y = 2 / 14, 2 / 35
    assert a_h * p + (1 - a_h) * ema_h == pytest.approx(a_y * p + (1 - a_y) * ema_y)


def test_required_volume_meets_condition_exactly():
    hacim = pd.Series(np.arange(1, 31, dtype=float) * 1000)
    v = pv.gereken_hacim(hacim)
    yeni = pd.concat([hacim, pd.Series([v])], ignore_index=True)
    assert v == pytest.approx(1.05 * yeni.iloc[-20:].mean())


def _sonuc_of(bars: pd.DataFrame) -> pd.DataFrame:
    return pd.concat([bars, bluetsman.compute(bars)], axis=1)


def test_trigger_found_the_bar_before_a_real_signal():
    # 120 gün düşüş, ardından artan hacimli yükseliş: ilk sinyalden bir mum önce tetik bulunmalı
    down = np.linspace(100, 70, 120)
    up = 70 * 1.03 ** np.arange(1, 41)
    close = pd.Series(np.concatenate([down, up]), index=pd.bdate_range("2025-01-01", periods=160))
    vol = np.concatenate([np.full(120, 1e6), 1e6 * 1.1 ** np.arange(1, 41)])
    bars = pd.DataFrame({"Open": close.shift(1).fillna(close.iloc[0]), "High": close * 1.01, "Low": close * 0.99,
                         "Close": close, "Volume": vol})
    k = int(np.argmax(bluetsman.compute(bars)["buy_signal"].to_numpy()))
    assert k > 0
    tetik = pv.sinyal_tetigi(_sonuc_of(bars.iloc[:k]))
    assert tetik is not None
    assert 0 <= tetik["artis"] <= pv.TETIK_MAX_ARTIS
    assert tetik["skor"] > 0 and tetik["hacim_kat"] > 1
    # Kesişim zaten olmuşsa (sinyal günü) yeni tetik yok
    assert pv.sinyal_tetigi(_sonuc_of(bars.iloc[: k + 1])) is None
    # Eksik koşul listesi: kesişimden sonra hesaplanmaz; hesaplanırsa yalnızca gerçek koşul adları içerir
    assert pv.eksik_kosullar(_sonuc_of(bars.iloc[: k + 1])) is None
    eksik = pv.eksik_kosullar(_sonuc_of(bars.iloc[:k]))
    assert eksik is None or (eksik["eksik"] and set(eksik["eksik"]) <= set(bluetsman.CONDITIONS))
    # Sürekli düşüşte (EMA 13 çok aşağıda) kesişim %5'ten uzak: ne tetik ne eksik listesi
    dusus = bars.iloc[:110]
    assert pv.sinyal_tetigi(_sonuc_of(dusus)) is None and pv.eksik_kosullar(_sonuc_of(dusus)) is None
    # İki mum önceden: kesişim ertesi gün oluyorsa (1 mum kala) iki günlük tetik yok; düşüşte de yok
    assert pv.iki_gun_tetigi(_sonuc_of(bars.iloc[:k])) is None
    assert pv.iki_gun_tetigi(_sonuc_of(dusus)) is None
    iki = pv.iki_gun_tetigi(_sonuc_of(bars.iloc[: k - 1]))
    assert iki is not None and 0 <= iki["oran"] <= pv.IKI_GUN_ADIMLARI[-1]
    assert iki["fiyat2"] == pytest.approx(iki["fiyat1"] * (1 + iki["oran"])) and iki["skor"] > 0


def test_signal_history_marks_kinds_and_forward_return():
    s = _sonuc(buy=[0], kar_al=[3], sat=[9])
    gecmis = pv.sinyal_gecmisi(s, horizon=2)
    assert list(gecmis["tur"]) == ["sat", "kar_al", "alim"]  # en yeni üstte
    assert list(gecmis["score"]) == [66.0, 45.0, 80.0]
    assert gecmis["forward_return"].iloc[2] == pytest.approx((102 / 100 - 1) * 100)
    assert gecmis["forward_return"].iloc[0] == pytest.approx((111 / 109 - 1) * 100)


def test_both_horizons_at_once_and_trimming():
    df = _random_walk(1200)
    birlikte = pv.analizler(df)
    assert birlikte[pv.KISA].equals(pv.analiz(df, pv.KISA)) and birlikte[pv.ORTA].equals(pv.analiz(df, pv.ORTA))
    assert len(birlikte[pv.KISA]) == pv.TARAMA_BARLARI[pv.KISA]
    tam = pv.analiz(df, pv.KISA, kirp=False)
    assert len(tam) == 1200
    # Kırpılmış sonuç, tüm geçmişle hesaplanan sonucun son barlarıyla aynıdır
    assert birlikte[pv.KISA]["score"].equals(tam["score"].iloc[-pv.TARAMA_BARLARI[pv.KISA]:])
