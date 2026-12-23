"""Canlı karne: her akşam kaydedilen adayların sonradan ne yaptığı.

Kayıtları tools/aday_kaydet.py yazar (GitHub Actions, .github/workflows/karne.yml), deponun `karne` dalına;
panel oradan okur. Kayıt sonradan değiştirilmez, böylece sonuçlar geriye dönük düzeltilemez.
Getiri hesabı araştırmayla aynıdır: ertesi günün açılışından alış, UFUK. günün kapanışından satış, maliyet sonrası.
"""

import io

import numpy as np
import pandas as pd
import requests

import tahmin

URL = "https://raw.githubusercontent.com/mehmet-yuksell/Bist30/karne/aday_karnesi.csv"
SUTUNLAR = ["tarih", "sira", "kod", "fiyat", "risk", "puan", "surum"]
ANLAMLI_SAYI = 200  # bundan az sonuçlanmış adayla oranlar yorumlanmaz (5 aday × 40 işlem günü)


def bos() -> pd.DataFrame:
    return pd.DataFrame(columns=SUTUNLAR)


def oku(metin: str) -> pd.DataFrame:
    if not metin.strip():
        return bos()
    k = pd.read_csv(io.StringIO(metin), dtype={"kod": str})
    k["tarih"] = pd.to_datetime(k["tarih"])
    return k[SUTUNLAR]


def yaz(kayit: pd.DataFrame) -> str:
    k = kayit[SUTUNLAR].copy()
    k["tarih"] = pd.to_datetime(k["tarih"]).dt.strftime("%Y-%m-%d")
    return k.to_csv(index=False, lineterminator="\n")


def indir(url: str = URL, timeout: float = 6.0) -> pd.DataFrame | None:
    """Yayımlanmış kayıtlar. Henüz kayıt yoksa boş tablo; ağ hatasında None."""
    try:
        yanit = requests.get(url, timeout=timeout)
        if yanit.status_code == 404:
            return bos()
        yanit.raise_for_status()
        yanit.encoding = "utf-8"
        return oku(yanit.text)
    except (requests.RequestException, ValueError, KeyError):
        return None


def gun_kaydi(t: pd.DataFrame) -> pd.DataFrame:
    """tahmin.tablo() çıktısından o günün kayıt satırları."""
    a = tahmin.adaylar(t)
    return pd.DataFrame({
        "tarih": t.attrs["tarih"], "sira": range(1, len(a) + 1), "kod": a.index, "fiyat": a["fiyat"].round(4).to_numpy(),
        "risk": a["risk"].round(4).to_numpy(), "puan": a["puan"].round(4).to_numpy(), "surum": tahmin.KURAL_SURUMU,
    }, columns=SUTUNLAR)


def ekle(kayit: pd.DataFrame, yeni: pd.DataFrame) -> pd.DataFrame:
    """Yeni günü ekler; o gün zaten kayıtlıysa kayıt aynen kalır."""
    if yeni.empty or (kayit["tarih"] == yeni["tarih"].iloc[0]).any():
        return kayit
    return yeni if kayit.empty else pd.concat([kayit, yeni], ignore_index=True)


def getiriler(sonuclar: dict[str, pd.DataFrame], ufuk: int = tahmin.UFUK) -> pd.DataFrame:
    """Tarih × hisse: o gün seçilseydi `ufuk` gün sonraki net getiri (oran); sonuçlanmadıysa NaN."""
    acilis = pd.DataFrame({k: s["Open"] for k, s in sonuclar.items()})
    kapanis = pd.DataFrame({k: s["Close"] for k, s in sonuclar.items()})
    return kapanis.shift(-ufuk) / acilis.shift(-1) - 1 - tahmin.MALIYET


def degerlendir(kayit: pd.DataFrame, sonuclar: dict[str, pd.DataFrame], ufuk: int = tahmin.UFUK) -> dict:
    """Kayıtlı adayların sonuçları.

    Döner: satirlar (en yeni önce: tarih, sira, kod, fiyat, risk, simdi [aday günü kapanışından bu yana, oran],
    gecen [aradan geçen işlem günü],
    sonuc [10 günlük net getiri ya da NaN], cikis [ilk SAT/STOP koşulu ya da None]) ve ozet (n, gun, arti,
    buyuk_kayip, ortalama, piyasa_arti, piyasa_buyuk_kayip, piyasa_ortalama; oranlar % cinsinden) ya da None.
    """
    k = kayit[(kayit["surum"] == tahmin.KURAL_SURUMU) & kayit["kod"].isin(list(sonuclar))].copy()
    if k.empty:
        return {"satirlar": [], "ozet": None, "ilk": None}
    g = getiriler(sonuclar, ufuk)
    satirlar = []
    for s in k.itertuples():
        sonuc = sonuclar[s.kod]
        var = s.tarih in sonuc.index
        # Aday günü fiyatı kayıttan değil güncel seriden alınır: arada bölünme olduysa ikisi aynı ölçekte kalır
        simdi = float(sonuc["Close"].iloc[-1] / sonuc["Close"].loc[s.tarih] - 1) if var else np.nan
        satirlar.append({"tarih": s.tarih, "sira": int(s.sira), "kod": s.kod, "fiyat": float(s.fiyat), "risk": float(s.risk),
                         "simdi": simdi, "gecen": int((sonuc.index > s.tarih).sum()),
                         "sonuc": float(g.at[s.tarih, s.kod]) if s.tarih in g.index else np.nan,
                         "cikis": tahmin.cikis_uyarisi(sonuc, s.tarih) if var else None})
    satirlar.sort(key=lambda s: (-s["tarih"].value, s["sira"]))
    biten = pd.Series([s["sonuc"] for s in satirlar], dtype=float).dropna()
    ozet = None
    if len(biten):
        gunler = sorted({s["tarih"] for s in satirlar if not np.isnan(s["sonuc"])})
        piyasa = pd.Series(g.loc[gunler].to_numpy().ravel()).dropna()
        ozet = {"n": len(biten), "gun": len(gunler), **_oranlar(biten),
                **{f"piyasa_{ad}": v for ad, v in _oranlar(piyasa).items()}}
    return {"satirlar": satirlar, "ozet": ozet, "ilk": k["tarih"].min()}


def _oranlar(net: pd.Series) -> dict:
    return {"arti": float((net > 0).mean() * 100),
            "buyuk_kayip": float((net + tahmin.MALIYET <= tahmin.BUYUK_KAYIP).mean() * 100),
            "ortalama": float(net.mean() * 100)}
