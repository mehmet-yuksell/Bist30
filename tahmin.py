"""Düşüş riski tahmini ve "Düşükte ve Sağlam Adaylar" kuralı (arayüzden bağımsız).

Araştırma (2026-12-23): 609 hisse, 2015-2026, her gün en çok işlem gören 100 hisse; karar gün sonunda, alış
ertesi günün açılışında, satış 10. işlem gününün kapanışında, gidiş-dönüş maliyet %0,4.
- Yükselişi güvenilir biçimde önceden bilen bir kural bulunamadı (bu yüzden burada "yükselir" tahmini yoktur).
- Düşüş riski ayırt edilebiliyor: dusus_riski, hissenin 10 işlem günü içinde %10 ya da daha fazla kaybettirme
  ihtimalini verir. Lojistik regresyon; 2018-2026'da her yıl yalnızca önceki yılların verisiyle sınandı.
- Aday kuralı büyük kayıp oranını 12 yılın 12'sinde rastgele seçimin altında tuttu; daha yüksek getiri
  sağladığı kanıtlı değildir (GECMIS_SONUC).

Kural değişirse KURAL_SURUMU artırılır: canlı karne (karne.py) sürümleri birbirine karıştırmaz.
"""

import numpy as np
import pandas as pd

import bluetsman
import panel_veri as pv

KURAL_SURUMU = 1
UFUK = 10                # işlem günü
BUYUK_KAYIP = -0.10
MALIYET = 0.004          # gidiş-dönüş
ADAY_SAYISI = 5
TEYIT_PENCERESI = 10     # bundan eski alım sinyali teyit sayılmaz
MIN_BAR = 150

# "Düşükte, sıçramamış" süzgeci
MAX_GUNLUK_ARTIS = 0.04      # bugün %4'ten az yükselmiş
MAX_EMA20_UZAMA = 0.5        # EMA 20'nin en fazla 0,5 ATR üstünde
MAX_ZIRVE20 = 0.97           # 20 günlük zirvenin en az %3 altında

# Aday kuralının ve aynı günlerde rastgele hissenin 2015-2026 sonucu (10 işlem günü, maliyet sonrası, %)
GECMIS_SONUC = {
    "aday": {"n": 14927, "arti": 49.9, "buyuk_kayip": 5.5, "ortalama": 0.52},
    "rastgele": {"arti": 48.3, "buyuk_kayip": 10.7, "ortalama": 0.39},
}

# Lojistik regresyon (298.408 hisse-gün, 2015-2026): değer [alt, ust] aralığına kırpılır, standartlaştırılır.
_MODEL = pd.DataFrame(
    [
        ("vol_20", -4.659821, -2.595131, -3.658831, 0.441007, 0.293571),
        ("vol_60", -4.415988, -2.674575, -3.579649, 0.379297, 0.298192),
        ("max_20", -4.250532, -1.615469, -2.938897, 0.545402, -0.093261),
        ("zirve_52", 0.219948, 0.997067, 0.764038, 0.172255, -0.175816),
        ("trend_200", -0.510922, 1.577444, 0.155146, 0.344110, 0.206824),
        ("mom_1", -0.366315, 0.634495, 0.028758, 0.161227, -0.105648),
        ("ret_5", -0.194968, 0.242187, 0.005243, 0.069843, -0.016479),
        ("uzama_e20", -3.271280, 4.082164, 0.167094, 1.480207, 0.338922),
        ("rsi_14", 22.614499, 82.956332, 52.638466, 12.938221, -0.246281),
        ("hacim_trend", -1.419539, 1.019708, -0.096885, 0.476575, 0.048466),
    ],
    columns=["ad", "alt", "ust", "ort", "std", "w"],
).set_index("ad")
_SABIT = -2.265597
_LOG = ("vol_20", "vol_60", "max_20", "hacim_trend")
# Ham olasılık -> 2018-2026'da o olasılığı alan hisselerin gerçekte ne kadarı %10+ kaybettirdi
_KALIBRASYON = ((0.044, 0.060, 0.071, 0.083, 0.096, 0.113, 0.141, 0.222),
                (0.063, 0.081, 0.089, 0.099, 0.115, 0.127, 0.178, 0.237))

RISK_GRUPLARI = ((0.09, "dusuk"), (0.13, "orta"), (0.20, "yuksek"), (np.inf, "cok_yuksek"))


def ozellikler(df: pd.DataFrame) -> pd.DataFrame:
    """Günlük barlardan (girdi() çıktısı ya da analiz() sonucu) her gün için özellikler; ileriye bakmaz."""
    c, h, l, v = df["Close"], df["High"], df["Low"], df["Volume"].astype(float)
    r1 = c / c.shift(1) - 1
    tl = c * v
    onceki = c.shift(1)
    tr = np.maximum(h - l, np.maximum((h - onceki).abs(), (l - onceki).abs()))
    wilder = {"alpha": 1 / 14, "adjust": False}
    atr = tr.ewm(**wilder).mean()
    yukari, asagi = r1.clip(lower=0).ewm(**wilder).mean(), (-r1.clip(upper=0)).ewm(**wilder).mean()
    return pd.DataFrame({
        "vol_20": r1.rolling(20).std(),
        "vol_60": r1.rolling(60, min_periods=40).std(),
        "max_20": r1.rolling(20).max(),
        "zirve_52": c / h.rolling(250, min_periods=130).max(),
        "trend_200": c / c.rolling(200, min_periods=130).mean() - 1,
        "mom_1": c / c.shift(21) - 1,
        "ret_5": c / c.shift(5) - 1,
        "uzama_e20": (c - c.ewm(span=20, adjust=False).mean()) / atr,
        "rsi_14": 100 - 100 / (1 + yukari / asagi),
        "hacim_trend": tl.rolling(10).mean() / tl.rolling(60, min_periods=40).mean(),
        "ret_1": r1,
        "zirve_20": c / h.rolling(20).max(),
    })


def ham_risk(oz: pd.DataFrame) -> pd.Series:
    """Modelin düzeltilmemiş olasılığı (0-1). Geçmişi yetmeyen satırlarda NaN."""
    x = oz[list(_MODEL.index)].astype(float).copy()
    for ad in _LOG:
        x[ad] = np.log(x[ad].clip(lower=1e-3))
    z = (x.clip(_MODEL["alt"], _MODEL["ust"], axis=1) - _MODEL["ort"]) / _MODEL["std"]
    return 1 / (1 + np.exp(-(_SABIT + (z * _MODEL["w"]).sum(axis=1, skipna=False))))


def dusus_riski(oz: pd.DataFrame) -> pd.Series:
    """10 işlem günü içinde %10+ kaybettirme ihtimali (0-1), geçmişte gerçekleşen oranlara göre düzeltilmiş."""
    ham = ham_risk(oz)
    return pd.Series(np.interp(ham, *_KALIBRASYON), index=oz.index).where(ham.notna())


def risk_grubu(risk: float) -> str:
    return next(ad for sinir, ad in RISK_GRUPLARI if risk < sinir)


def son_risk(sonuc: pd.DataFrame | None) -> float | None:
    """Tek hissenin son bardaki düşüş riski; geçmiş yetmiyorsa None."""
    if sonuc is None or len(sonuc) < MIN_BAR:
        return None
    risk = dusus_riski(ozellikler(sonuc).iloc[[-1]]).iloc[0]
    return None if pd.isna(risk) else float(risk)


def tablo(sonuclar: dict[str, pd.DataFrame], tarih: pd.Timestamp | None = None) -> pd.DataFrame:
    """Bir günün (verilmezse en son gün) tüm hisseleri: risk, sıralama puanı, süzgeç. O gün barı olmayanlar yok."""
    if not sonuclar:
        return pd.DataFrame()
    tarih = tarih if tarih is not None else max(s.index[-1] for s in sonuclar.values())
    satirlar = {}
    for kod, sonuc in sonuclar.items():
        gecmis = sonuc.loc[:tarih]
        if len(gecmis) < MIN_BAR or gecmis.index[-1] != tarih:
            continue
        satirlar[kod] = {**ozellikler(gecmis).iloc[-1].to_dict(), "alim_skoru": float(gecmis["score"].iloc[-1]),
                         "fiyat": float(gecmis["Close"].iloc[-1])}
    if not satirlar:
        return pd.DataFrame()
    t = pd.DataFrame.from_dict(satirlar, orient="index")
    t["risk"] = dusus_riski(t)

    def sira(ad: str) -> pd.Series:
        return t[ad].rank(pct=True) - 0.5

    t["puan"] = -sira("vol_20") - sira("max_20") + sira("zirve_52") + 0.5 * sira("alim_skoru")
    t["dusukte"] = ((t["ret_1"] < MAX_GUNLUK_ARTIS) & (t["uzama_e20"] < MAX_EMA20_UZAMA)
                    & (t["zirve_20"] < MAX_ZIRVE20))
    t.attrs["tarih"] = tarih
    return t


def adaylar(t: pd.DataFrame, n: int = ADAY_SAYISI) -> pd.DataFrame:
    """tablo() çıktısından süzgeci geçen en yüksek puanlı n hisse."""
    if t.empty:
        return t
    return t[t["dusukte"] & t["puan"].notna()].sort_values("puan", ascending=False, kind="stable").head(n)


def teyit(sonuc: pd.DataFrame) -> dict:
    """Bluetsman'ın bu hissedeki son durumu:
    - {"durum": "alim", "once": n}: alım sinyali son TEYIT_PENCERESI barda geldi ve pozisyon hâlâ açık
    - {"durum": "eski"}: pozisyon açık ama alım sinyali daha eski (bugünkü aday için teyit sayılmaz)
    - {"durum": "yakin", "uzaklik": oran}: kesişime en fazla %5
    - {"durum": "bekliyor"}
    """
    if bool(sonuc["pozisyonda"].iloc[-1]):
        alim = pv.son_alim(sonuc, TEYIT_PENCERESI + 1)
        return {"durum": "alim", "once": alim["once"]} if alim else {"durum": "eski"}
    uzaklik = pv.kesisim_uzakligi(sonuc.iloc[[-1]]).iloc[0]
    if pd.notna(uzaklik) and uzaklik <= pv.TETIK_MAX_ARTIS:
        return {"durum": "yakin", "uzaklik": float(uzaklik)}
    return {"durum": "bekliyor"}


def cikis_uyarisi(sonuc: pd.DataFrame, tarih: pd.Timestamp) -> dict | None:
    """Aday `tarih` günü seçildiyse, sonrasında gelen ilk çıkış koşulu: Satım göstergesinin kuralları, giriş
    aday günü kapanışıymış gibi uygulanır (STOP: kapanış < giriş − 2 × ATR; SAT: satış kesişimi + skor ≥ 70).
    Döner: {tur, ad, tarih} ya da None."""
    if tarih not in sonuc.index:
        return None
    giris = sonuc.loc[tarih]
    sonra = sonuc.loc[sonuc.index > tarih]
    on = pv.SATIS_ONEKI
    stop = sonra["Close"] < float(giris["Close"]) - bluetsman.STOP_MULTIPLIER * float(giris["atr"])
    sat = sonra[on + "ema_cross"].astype(bool) & (sonra[on + "sell_score"] >= bluetsman.STRONG_SCORE)
    olay = stop | sat
    if not olay.any():
        return None
    gun = olay.idxmax()
    return {"tur": "stop", "ad": "STOP", "tarih": gun} if stop[gun] else {"tur": "sat", "ad": "SAT", "tarih": gun}
