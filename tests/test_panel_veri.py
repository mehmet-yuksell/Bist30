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
    assert kisa["s_sell_score"].equals(bluetsman.compute(pv.girdi(df))["s_sell_score"])
    assert orta["score"].equals(bluetsman.compute(pv.haftalik(pv.girdi(df)))["score"])
    assert pv.analiz(_random_walk(50), pv.KISA) is None  # 60 günden az
    assert pv.analiz(_random_walk(150), pv.ORTA) is None  # 40 haftadan az


# ---------------------------------------------------------------------------
# Sinyal listeleri
# ---------------------------------------------------------------------------

def _sonuc(buy: list[int] = (), kar_al: list[int] = (), sat: list[int] = (), stop: list[int] = (),
           n: int = 12, pozisyonda: bool = False) -> pd.DataFrame:
    """pozisyonda: son bardaki pozisyon durumu (acik_alim yalnızca buna bakar)."""
    idx = pd.bdate_range("2026-11-02", periods=n)
    df = pd.DataFrame({"Close": np.linspace(100, 111, n), "score": 50.0, "buy_signal": False,
                       "s_kar_al": False, "s_sat": False, "s_stop": False, "s_sell_score": 0.0,
                       "pozisyonda": False, "kar_zarar": np.nan, "cikis_kar_zarar": np.nan}, index=idx)
    df.iloc[-1, df.columns.get_loc("pozisyonda")] = pozisyonda
    for i in buy:
        df.iloc[i, df.columns.get_loc("buy_signal")] = True
        df.iloc[i, df.columns.get_loc("score")] = 80.0
    for col, positions, score in (("s_kar_al", kar_al, 55.0), ("s_sat", sat, 75.0), ("s_stop", stop, 20.0)):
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
    s = _sonuc(kar_al=[7, 10], sat=[10], stop=[5, 7])
    sinyaller = pv.satis_sinyalleri(s, 10)
    # Aynı barda birden fazla tür varsa öncelik: STOP > SAT > KAR AL
    assert [(x["once"], x["ad"]) for x in sinyaller] == [(1, "SAT"), (4, "STOP"), (6, "STOP")]
    assert pv.son_satis(s, 10)["skor"] == 75.0
    assert pv.son_satis(s, 1) is None


def test_sell_signal_carries_profit_loss():
    s = _sonuc(stop=[9], kar_al=[6])
    s.iloc[9, s.columns.get_loc("cikis_kar_zarar")] = -4.5   # pozisyonu kapatan sinyal: çıkış K/Z
    s.iloc[6, s.columns.get_loc("kar_zarar")] = 3.0          # KAR AL (kısmi): o anki K/Z
    sinyaller = pv.satis_sinyalleri(s, 10)
    assert [(x["ad"], x["kz"]) for x in sinyaller] == [("STOP", -4.5), ("KAR AL", 3.0)]


def test_open_buy_follows_position_state():
    assert pv.acik_alim(_sonuc(buy=[8], pozisyonda=True), 6)["once"] == 3
    assert pv.acik_alim(_sonuc(buy=[8], sat=[10], pozisyonda=False), 6) is None  # SAT pozisyonu kapattı
    # KAR AL "kısmi sat": pozisyon açık kalır, alım hâlâ açık sayılır
    assert pv.acik_alim(_sonuc(buy=[8], kar_al=[10], pozisyonda=True), 6)["once"] == 3
    assert pv.acik_alim(_sonuc(buy=[2], pozisyonda=True), 6) is None  # alım pencere dışında


A_H, A_Y = 2 / (bluetsman.EMA_FAST + 1), 2 / (bluetsman.EMA_SLOW + 1)


def _aday_sonuc(skorlar: list[float], uzaklik: float = 0.02, n: int = 15, pozisyonda: bool = False) -> pd.DataFrame:
    """EMA'lar, kesişim için gereken kapanış kapanıştan `uzaklik` kadar yukarıda olacak şekilde kurulur."""
    idx = pd.bdate_range("2026-11-02", periods=n)
    df = pd.DataFrame({"Open": np.linspace(100, 114, n)}, index=idx)
    df["Close"] = df["Open"] + 0.5
    df["ema_slow"] = df["Close"]
    hedef = df["Close"] * (1 + uzaklik)   # kesisim_fiyati bu olsun
    df["ema_fast"] = ((1 - A_Y) * df["ema_slow"] - hedef * (A_H - A_Y)) / (1 - A_H)
    df["score"] = (list(skorlar) + [50.0] * n)[:n]
    df["pozisyonda"] = pozisyonda
    return df


def test_candidate_distance_helper_matches_cross_price():
    s = _aday_sonuc([80.0], uzaklik=0.025)
    assert pv.kesisim_uzakligi(s).iloc[0] == pytest.approx(0.025)
    satir = s.iloc[0]
    assert pv.kesisim_fiyati(satir["ema_fast"], satir["ema_slow"]) == pytest.approx(satir["Close"] * 1.025)
    ust = s.copy()
    ust["ema_fast"] = ust["ema_slow"] + 1   # EMA 13 zaten üstte: uzaklık tanımsız
    assert pv.kesisim_uzakligi(ust).isna().all()


def test_candidate_needs_closeness_score_and_free_position():
    assert pv.aday_mi(_aday_sonuc([80.0, 69.0, 70.0])).tolist()[:3] == [True, False, True]
    assert not pv.aday_mi(_aday_sonuc([90.0], uzaklik=0.04)).iloc[0]      # kesişime %3'ten uzak
    assert not pv.aday_mi(_aday_sonuc([90.0], pozisyonda=True)).iloc[0]   # pozisyon zaten açık


def test_todays_candidates_sorted_by_score():
    son = {"A": _aday_sonuc([0] * 14 + [75.0]), "B": _aday_sonuc([0] * 14 + [88.0], uzaklik=0.01),
           "C": _aday_sonuc([0] * 14 + [95.0], pozisyonda=True)}
    adaylar = pv.gunun_adaylari(son)
    assert [a["kod"] for a in adaylar] == ["B", "A"]
    assert adaylar[0]["uzaklik"] == pytest.approx(0.01) and adaylar[0]["skor"] == 88.0 and adaylar[0]["once"] == 0


def test_candidates_fall_back_to_recent_days():
    # Son iki günde aday yok, 3. gün (2 bar önce) var: o günün adayı gösterilir
    a = _aday_sonuc([0] * 12 + [82.0, 0, 0])
    adaylar = pv.gunun_adaylari({"A": a})
    assert adaylar[0]["once"] == 2 and adaylar[0]["skor"] == 82.0
    assert adaylar[0]["degisim"] == pytest.approx((a["Close"].iloc[-1] / a["Close"].iloc[-3] - 1) * 100)
    # Pencere dışındaysa (3 bar önce) aday yok
    assert pv.gunun_adaylari({"A": _aday_sonuc([0] * 11 + [82.0, 0, 0, 0])}) == []


def test_near_candidates_free_and_close_then_score():
    adaylar = pv.yakin_adaylar({
        "A": _aday_sonuc([40.0] * 15, uzaklik=0.045),
        "B": _aday_sonuc([60.0] * 15, uzaklik=0.01),
        "C": _aday_sonuc([90.0] * 15, uzaklik=0.08),                    # kesişime %5'ten uzak: dışarıda
        "D": _aday_sonuc([95.0] * 15, uzaklik=0.01, pozisyonda=True),   # pozisyon açık: dışarıda
    })
    assert [a["kod"] for a in adaylar] == ["B", "A"]
    assert adaylar[0]["yakin"] and adaylar[0]["once"] == 0 and adaylar[0]["uzaklik"] == pytest.approx(0.01)
    # Kesişime yakın hisse yoksa pozisyonu boş tüm hisseler skora göre
    uzak = pv.yakin_adaylar({"C": _aday_sonuc([90.0] * 15, uzaklik=0.08), "E": _aday_sonuc([70.0] * 15, uzaklik=0.2)})
    assert [a["kod"] for a in uzak] == ["C", "E"]
    # Hepsinin pozisyonu açıksa aday yok
    assert pv.yakin_adaylar({"D": _aday_sonuc([95.0] * 15, pozisyonda=True)}) == []


def test_candidate_history_picks_top_score_and_measures_forward_return():
    a = _aday_sonuc([80.0, 0.0, 0.0])
    b = _aday_sonuc([90.0, 0.0, 75.0])
    b["Close"] = b["Open"] - 1.0  # B'nin her kapanışı açılışın altında
    b["ema_slow"] = b["Close"]
    b["ema_fast"] = ((1 - A_Y) * b["ema_slow"] - b["Close"] * 1.02 * (A_H - A_Y)) / (1 - A_H)
    g = pv.aday_gecmisi({"A": a, "B": b}, horizon=2)
    # 0. gün: B (90) seçilir -> 1. gün açılış 101, 2. gün kapanış 101 -> %0 (artı sayılmaz)
    # 2. gün: B (75) seçilir -> 3. gün açılış 103, 4. gün kapanış 103 -> %0
    assert g["secim"] == 2 and g["arti_pct"] == 0.0
    assert g["ortalama"] == pytest.approx(0.0)
    assert pv.aday_gecmisi({"A": _aday_sonuc([], pozisyonda=True)})["secim"] == 0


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
    # Zayıf bileşen listesi: kesişimden sonra (pozisyon açık) hesaplanmaz; hesaplanırsa yalnızca gerçek
    # bileşen adları ve 50'nin altında bir skor içerir
    assert pv.eksik_kosullar(_sonuc_of(bars.iloc[: k + 1])) is None
    eksik = pv.eksik_kosullar(_sonuc_of(bars.iloc[:k]))
    assert eksik is None or (set(eksik["eksik"]) <= set(bluetsman.COMPONENTS) and eksik["skor"] < bluetsman.MIN_SCORE)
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
    s = _sonuc(buy=[0], kar_al=[3], stop=[6], sat=[9])
    gecmis = pv.sinyal_gecmisi(s, horizon=2)
    assert list(gecmis["tur"]) == ["sat", "stop", "kar_al", "alim"]  # en yeni üstte
    assert list(gecmis["score"]) == [75.0, 20.0, 55.0, 80.0]
    assert gecmis["forward_return"].iloc[3] == pytest.approx((102 / 100 - 1) * 100)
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
