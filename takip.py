"""Takip Listem: liste modeli, hisse satırları ve karar özeti (arayüzden bağımsız).

Liste kaydı: {"kod": "THYAO", "alis": 310.5 | None, "adet": 100 | None, "not": "..."}.
Alış fiyatı girilmiş hisse "elimde var" sayılır.

Karar özeti (bir hisse birden fazla grupta olabilir; "yakın" = son 5 bar içinde; sinyaller
yalnızca Bluetsman v2'den, iki vade için ayrı ayrı):
- Satışı değerlendir: elimde ve SAT sinyali geldi.
- Kâr almayı düşün: elimde ve KAR AL sinyali geldi.
- Alımı değerlendir: elimde değil, alım sinyali geldi ve ardından satış sinyali gelmedi.
- Takipte kal: EMA 13 EMA 34'ün %1'inden yakın ve alım skoru son 3 bardır yükseliyor (günlük).
- Sinyale 1 mum: elimde değil ve günlük alım sinyali için gereken kapanış %5'ten yakın
  (panel_veri.sinyal_tetigi; seans sürerken bugünkü kapanış için).
"""

import json
import re

import numpy as np
import pandas as pd

import panel_veri as pv

KOD_DESENI = re.compile(r"^[A-Z0-9]{2,6}$")
SURUM = 1
SINYAL_PENCERESI = 10  # son sinyal için bakılan bar
YAKIN = 5              # karar özetinde "geldi" sayılan bar
EMA_YAKINLIK = 0.01

GRUPLAR = {
    "sat": "🔴 Satışı değerlendir",
    "kar": "🟡 Kâr almayı düşün",
    "al": "🟢 Alımı değerlendir",
    "tetik": "🔔 Sinyale 1 mum",
    "tetik2": "⏳ Sinyale 2 mum",
    "izle": "👀 Takipte kal",
}


# ---------------------------------------------------------------------------
# Liste modeli
# ---------------------------------------------------------------------------

def kod_temizle(kod: str | None) -> str | None:
    """'thyao.is' -> 'THYAO'; geçersizse None."""
    if not kod:
        return None
    kod = str(kod).strip().upper().removesuffix(".IS")
    return kod if KOD_DESENI.match(kod) else None


def _sayi(deger, tam: bool = False):
    if deger is None or (isinstance(deger, float) and np.isnan(deger)) or deger == "":
        return None
    try:
        sayi = float(deger)
    except (TypeError, ValueError):
        return None
    if sayi <= 0:
        return None
    return int(sayi) if tam else sayi


def yeni_kayit(kod: str, alis=None, adet=None, not_: str = "") -> dict:
    temiz = kod_temizle(kod)
    if temiz is None:
        raise ValueError(f"Geçersiz hisse kodu: {kod!r}")
    return {"kod": temiz, "alis": _sayi(alis), "adet": _sayi(adet, tam=True), "not": str(not_ or "").strip()[:200]}


def elimde(kayit: dict) -> bool:
    return kayit.get("alis") is not None


def ekle(liste: list[dict], kayit: dict) -> list[dict]:
    """Aynı kod varsa günceller, yoksa sona ekler (yeni liste döner)."""
    yeni = [k for k in liste if k["kod"] != kayit["kod"]]
    konum = next((i for i, k in enumerate(liste) if k["kod"] == kayit["kod"]), len(yeni))
    yeni.insert(konum, kayit)
    return yeni


def json_yaz(liste: list[dict]) -> str:
    return json.dumps({"surum": SURUM, "hisseler": liste}, ensure_ascii=False)


def json_oku(metin: str | bytes) -> list[dict]:
    """İndirilen/yüklenen ya da localStorage'daki JSON'dan liste; bozuksa ValueError."""
    if isinstance(metin, bytes):
        metin = metin.decode("utf-8")
    if not metin or not metin.strip():
        return []
    try:
        veri = json.loads(metin)
    except json.JSONDecodeError as exc:
        raise ValueError("Dosya geçerli bir JSON değil.") from exc
    hisseler = veri.get("hisseler") if isinstance(veri, dict) else veri
    if not isinstance(hisseler, list):
        raise ValueError("JSON içinde hisse listesi bulunamadı.")
    liste: list[dict] = []
    for h in hisseler:
        if not isinstance(h, dict):
            continue
        try:
            liste = ekle(liste, yeni_kayit(h.get("kod"), h.get("alis"), h.get("adet"), h.get("not", "")))
        except ValueError:
            continue
    return liste


def ekstra_kodlar(liste: list[dict], bist100: set[str] | dict) -> tuple[str, ...]:
    """Toplu indirmeye eklenecek BIST 100 dışı kodlar (sıralı, önbellek anahtarı kararlı kalsın)."""
    return tuple(sorted({k["kod"] for k in liste} - set(bist100)))


# ---------------------------------------------------------------------------
# Satırlar
# ---------------------------------------------------------------------------

def vade_ozeti(sonuc: pd.DataFrame | None) -> dict | None:
    """Bir vadenin son bar özeti: alım skoru, son alım/satış sinyali, EMA yakınlığı."""
    if sonuc is None or sonuc.empty:
        return None
    son = sonuc.iloc[-1]
    skorlar = sonuc["score"].iloc[-3:].to_numpy()
    yavas = float(son["ema_slow"])
    return {
        "skor": float(son["score"]),
        "al": pv.son_alim(sonuc, SINYAL_PENCERESI),     # {once, skor, fiyat, ...} ya da None
        "acik_al": pv.acik_alim(sonuc, YAKIN + 1),      # ardından satış gelmemiş yakın alım sinyali
        "sat": pv.son_satis(sonuc, SINYAL_PENCERESI),   # {tur, ad, once, skor, ...} ya da None
        "skor_artiyor": len(skorlar) == 3 and bool(skorlar[0] < skorlar[1] < skorlar[2]),
        "ema_yakin": yavas > 0 and abs(float(son["ema_fast"]) - yavas) / yavas < EMA_YAKINLIK,
        # Bir sonraki mum için ve (seans sürerken) bugünkü mum için sinyal tetiği
        "tetik": {"yarin": pv.sinyal_tetigi(sonuc), "bugun": pv.sinyal_tetigi(sonuc.iloc[:-1])},
        "tetik2": {"yarin": pv.iki_gun_tetigi(sonuc), "bugun": pv.iki_gun_tetigi(sonuc.iloc[:-1])},
    }


def satir(kayit: dict, df: pd.DataFrame | None) -> dict:
    """Bir takip listesi hissesinin iki vade özeti, fiyat ve (elimdeyse) kâr/zarar."""
    out = {**kayit, "veri": df is not None and len(df) >= 2}
    if not out["veri"]:
        return out
    close = df["Close"]
    fiyat = float(close.iloc[-1])
    out["fiyat"] = fiyat
    out["tarih"] = pd.Timestamp(df.index[-1])
    out["degisim"] = float((close.iloc[-1] / close.iloc[-2] - 1) * 100)
    for vade, sonuc in pv.analizler(df).items():
        out[vade] = vade_ozeti(sonuc)
    if elimde(kayit):
        out["kz_pct"] = (fiyat / kayit["alis"] - 1) * 100
        out["kz_tl"] = (fiyat - kayit["alis"]) * kayit["adet"] if kayit.get("adet") else None
    return out


# ---------------------------------------------------------------------------
# Karar özeti
# ---------------------------------------------------------------------------

def karar_ozeti(satirlar: list[dict], seans: bool = False) -> dict[str, list[tuple[str, str]]]:
    """{grup: [(kod, neden)]}. seans: bugünkü mum henüz kapanmadı (tetik bugünkü kapanış için)."""
    gruplar = {g: [] for g in GRUPLAR}
    for s in satirlar:
        if not s.get("veri"):
            continue
        kod, sahip = s["kod"], elimde(s)
        for vade in (pv.KISA, pv.ORTA):
            v = s.get(vade)
            if not v:
                continue
            etiket = "günlük" if vade == pv.KISA else "haftalık"
            sat = v["sat"]
            if sahip and sat and sat["once"] <= YAKIN:
                grup = "kar" if sat["tur"] == "kar_al" else "sat"   # STOP ve SAT: satışı değerlendir
                gruplar[grup].append((kod, f"{sat['ad']} sinyali, skor {sat['skor']:.0f} ({etiket})"))
            elif not sahip and v["acik_al"]:
                gruplar["al"].append((kod, f"alım sinyali, skor {v['acik_al']['skor']:.0f} ({etiket})"))
        kisa = s.get(pv.KISA)
        tetik = kisa and kisa.get("tetik", {}).get("bugun" if seans else "yarin")
        if tetik and not sahip:
            ne_zaman = "bugün" if seans else "yarın"
            hacim = f" ve hacim ortalamanın ≥ {tetik['hacim_kat']:.2f} katı" if tetik.get("hacim_kat") else ""
            gruplar["tetik"].append((kod, f"{ne_zaman} kapanış ≥ {tetik['fiyat']:.2f}{hacim} olursa alım sinyali (günlük)"))
        iki = kisa and not tetik and kisa.get("tetik2", {}).get("bugun" if seans else "yarin")
        if iki and not sahip:
            ne_zaman = "yarın" if seans else "2 gün sonra"
            gruplar["tetik2"].append((kod, f"{ne_zaman} kapanış ≥ {iki['fiyat2']:.2f} olabilirse alım sinyali "
                                           f"(günde ≈ %{iki['oran'] * 100:.1f} yükselişle, günlük)"))
        if kisa and kisa["ema_yakin"] and kisa["skor_artiyor"]:
            gruplar["izle"].append((kod, "EMA 13 ile EMA 34 kesişmeye yakın, alım skoru 3 gündür yükseliyor"))
    return gruplar
