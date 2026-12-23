"""Düşüş riski modeli, aday kuralı ve canlı karne."""

import numpy as np
import pandas as pd
import pytest

import bluetsman
import karne
import panel_veri as pv
import tahmin


def _bars(oynaklik: float = 0.01, n: int = 320, tohum: int = 0, son: float = 0.0) -> pd.DataFrame:
    """Rastgele yürüyüş; son > 0 ise son gün o oranda sıçrar."""
    rng = np.random.default_rng(tohum)
    r = rng.normal(0, oynaklik, n)
    if son:
        r[-1] = son
    close = 100 * np.exp(np.cumsum(r))
    open_ = np.r_[100, close[:-1]]
    idx = pd.bdate_range(end="2026-12-23", periods=n)
    return pd.DataFrame({"Open": open_, "High": np.maximum(open_, close) * 1.003, "Low": np.minimum(open_, close) * 0.997,
                         "Close": close, "Volume": 1e6}, index=idx)


@pytest.fixture(scope="module")
def sonuclar():
    return {f"H{i}": pv.analiz(_bars(0.006 + 0.003 * i, tohum=i), pv.KISA) for i in range(10)}


def test_risk_formula_by_hand():
    # Tüm özellikler ortalamadayken yalnızca sabit kalır: 1 / (1 + e^2,265597)
    oz = tahmin._MODEL["ort"].copy()
    for ad in tahmin._LOG:
        oz[ad] = np.exp(oz[ad])
    satir = oz.to_frame().T
    ham = 1 / (1 + np.exp(2.265597))
    assert tahmin.ham_risk(satir).iloc[0] == pytest.approx(ham)
    assert tahmin.dusus_riski(satir).iloc[0] == pytest.approx(np.interp(ham, [0.083, 0.096], [0.099, 0.115]))


def test_risk_rises_with_volatility_and_stays_in_range():
    sakin, oynak = (tahmin.son_risk(pv.girdi(_bars(o, tohum=3))) for o in (0.008, 0.045))
    assert 0.06 <= sakin < oynak <= 0.24
    assert tahmin.risk_grubu(0.05) == "dusuk" and tahmin.risk_grubu(0.09) == "orta"
    assert tahmin.risk_grubu(0.13) == "yuksek" and tahmin.risk_grubu(0.20) == "cok_yuksek"


def test_risk_needs_history():
    assert tahmin.son_risk(None) is None
    assert tahmin.son_risk(pv.girdi(_bars(n=100))) is None


def test_features_do_not_look_ahead():
    df = _bars(0.02)
    tam, kesik = tahmin.ozellikler(df), tahmin.ozellikler(df.iloc[:-30])
    pd.testing.assert_series_equal(tam.iloc[-31], kesik.iloc[-1])


def test_candidates_exclude_jumps_and_rank_calm_first(sonuclar):
    t = tahmin.tablo(sonuclar)
    a = tahmin.adaylar(t)
    assert 0 < len(a) <= tahmin.ADAY_SAYISI
    assert a["puan"].is_monotonic_decreasing and a["dusukte"].all()
    assert (a["ret_1"] < 0.04).all() and (a["zirve_20"] < 0.97).all()
    # Aynı seri son gün %9 sıçrarsa aday olamaz
    sicrayan = pv.analiz(_bars(0.006, son=0.09), pv.KISA)
    assert not tahmin.tablo({**sonuclar, "X": sicrayan}).at["X", "dusukte"]


def test_stock_without_latest_bar_is_left_out(sonuclar):
    eski = {**sonuclar, "DURAN": sonuclar["H0"].iloc[:-2]}
    assert "DURAN" not in tahmin.tablo(eski).index
    assert tahmin.tablo({}).empty and tahmin.adaylar(tahmin.tablo({})).empty


def test_confirmation_states():
    s = pv.analiz(_bars(), pv.KISA)
    acik, yakin, uzak = s.copy(), s.copy(), s.copy()
    acik["pozisyonda"] = True
    acik["buy_signal"] = False
    acik.loc[acik.index[-4], "buy_signal"] = True
    assert tahmin.teyit(acik) == {"durum": "alim", "once": 3}
    acik["buy_signal"] = False
    acik.loc[acik.index[-40], "buy_signal"] = True   # 39 bar önceki alım bugünkü aday için teyit değildir
    assert tahmin.teyit(acik) == {"durum": "eski"}
    for d in (yakin, uzak):
        d["pozisyonda"] = False
    son = yakin.index[-1]
    yakin.loc[son, ["ema_fast", "ema_slow"]] = yakin.loc[son, "Close"] * np.array([0.999, 1.0])
    assert tahmin.teyit(yakin)["durum"] == "yakin"
    uzak.loc[son, ["ema_fast", "ema_slow"]] = uzak.loc[son, "Close"] * np.array([1.2, 1.4])
    assert tahmin.teyit(uzak)["durum"] == "bekliyor"


def _sonuc(kapanis: list[float], atr: float = 2.0) -> pd.DataFrame:
    idx = pd.bdate_range("2026-12-01", periods=len(kapanis))
    on = pv.SATIS_ONEKI
    return pd.DataFrame({"Open": kapanis, "Close": kapanis, "atr": atr, on + "ema_cross": False, on + "sell_score": 0.0},
                        index=idx).astype({"Open": float, "Close": float})


def test_exit_warning_stop_and_sell():
    s = _sonuc([100, 97, 96, 95.9, 90])
    gun = s.index[0]
    assert tahmin.cikis_uyarisi(s, gun) == {"tur": "stop", "ad": "STOP", "tarih": s.index[3]}   # 100 − 2×2 = 96 altı
    on = pv.SATIS_ONEKI
    s.loc[s.index[1], [on + "ema_cross", on + "sell_score"]] = [True, float(bluetsman.STRONG_SCORE)]
    assert tahmin.cikis_uyarisi(s, gun)["ad"] == "SAT"
    assert tahmin.cikis_uyarisi(_sonuc([100, 99, 98]), gun) is None
    assert tahmin.cikis_uyarisi(s, pd.Timestamp("2020-01-01")) is None


def _kayit(tarih, kodlar, surum=tahmin.KURAL_SURUMU) -> pd.DataFrame:
    return pd.DataFrame({"tarih": tarih, "sira": range(1, len(kodlar) + 1), "kod": kodlar, "fiyat": 100.0,
                         "risk": 0.07, "puan": 1.0, "surum": surum}, columns=karne.SUTUNLAR)


def test_scorecard_results_by_hand():
    a = _sonuc([100, 100, 105, 110, 120])   # ertesi açılış 100 -> 2. gün 105
    b = _sonuc([50, 50, 40, 40, 40])        # 50 -> 40: −%20
    gun = a.index[0]
    d = karne.degerlendir(_kayit(gun, ["A"]), {"A": a, "B": b}, ufuk=2)
    s, o = d["satirlar"][0], d["ozet"]
    assert s["sonuc"] == pytest.approx(0.05 - tahmin.MALIYET) and s["simdi"] == pytest.approx(0.20) and s["gecen"] == 4
    assert (o["n"], o["gun"], o["arti"], o["buyuk_kayip"]) == (1, 1, 100.0, 0.0)
    assert o["piyasa_arti"] == 50.0 and o["piyasa_buyuk_kayip"] == 50.0
    assert o["piyasa_ortalama"] == pytest.approx((5 - 20) / 2 - tahmin.MALIYET * 100)


def test_scorecard_waits_for_horizon_and_ignores_other_versions():
    a = _sonuc([100, 101, 102])
    d = karne.degerlendir(_kayit(a.index[-1], ["A"]), {"A": a}, ufuk=2)
    assert d["ozet"] is None and np.isnan(d["satirlar"][0]["sonuc"]) and d["satirlar"][0]["gecen"] == 0
    assert karne.degerlendir(_kayit(a.index[0], ["A"], surum=99), {"A": a})["satirlar"] == []
    assert karne.degerlendir(karne.bos(), {"A": a})["satirlar"] == []


def test_record_is_append_only_and_roundtrips(sonuclar):
    gun = karne.gun_kaydi(tahmin.tablo(sonuclar))
    ilk = karne.ekle(karne.bos(), gun)
    assert len(ilk) == len(gun) > 0
    degisik = gun.assign(kod="ZZZ")
    assert karne.ekle(ilk, degisik)["kod"].tolist() == gun["kod"].tolist()   # aynı gün ikinci kez yazılmaz
    geri = karne.oku(karne.yaz(ilk))
    assert geri["tarih"].tolist() == ilk["tarih"].tolist() and geri["kod"].tolist() == ilk["kod"].tolist()
    yeni_gun = gun.assign(tarih=gun["tarih"] + pd.Timedelta(days=1))
    assert len(karne.ekle(geri, yeni_gun)) == 2 * len(gun)


@pytest.mark.parametrize("durum, beklenen", [(404, 0), (500, None)])
def test_download_without_record_or_with_error(monkeypatch, durum, beklenen):
    yanit = karne.requests.Response()
    yanit.status_code = durum
    monkeypatch.setattr(karne.requests, "get", lambda *a, **k: yanit)
    k = karne.indir()
    assert k is None if beklenen is None else len(k) == beklenen
