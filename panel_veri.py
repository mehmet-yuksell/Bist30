"""Panel verisi: ham Yahoo tablosundan Bluetsman Alım 1.2 ve Satım 1.2 sinyalleri (arayüzden bağımsız).

- girdi: Yahoo'nun OHLCV tablosunu göstergelerin beklediği biçime getirir ve Yahoo'nun kaçırdığı
  ya da yanlış güne yazdığı bölünme/bedelsizleri onarır (bolunme_onar). Temettü düzeltmesi
  yapılmaz: TradingView'in varsayılan grafiği de yalnızca bölünmeye göre düzeltilmiştir, böylece
  sinyaller TradingView'de görülenle aynı fiyatlardan hesaplanır.
- Günlük vade günlük, haftalık vade haftalık (cuma kapanışlı) barlarla çalışır; iki gösterge de
  her iki vadede aynı Pine kurallarıyla hesaplanır. Haftalık son bar, haftanın son işlem günü
  kapanmadan tamamlanmış sayılmaz.
- Satış sinyalinin iki türü vardır: SAT (skor 61-100) ve KAR AL (skor 40-60).
"""

import pandas as pd

import bluetsman

KISA, ORTA = "kisa", "orta"
MIN_BARS = {KISA: 60, ORTA: 40}  # EMA 34 + ADX ısınması için en az bu kadar bar
OHLC = ["Open", "High", "Low", "Close"]
SATIS_TURLERI = (("sat", "SAT"), ("kar_al", "KAR AL"))  # öncelik sırası
SATIS_ONEKI = "s_"

# Borsa İstanbul'da günlük fiyat limiti ±%10'dur; açılış bu bandın dışındaysa o gün bir
# kurumsal işlem (bölünme, bedelsiz/bedelli sermaye artırımı) vardır. Yukarı yönde eşik
# yüksek tutulur: 15.02.2023'te deprem sonrası 5 günlük kapanışın ardından açılışta +%22'ye
# varan gerçek boşluklar oluştu; bunlar onarılmamalıdır.
SPLIT_DOWN_CLOSE = -0.125  # kapanıştan kapanışa en az bu kadar düşüş
SPLIT_DOWN_OPEN = -0.105   # ve açılış boşluğu en az bu kadar aşağı
SPLIT_UP_OPEN = 0.25       # yukarı yönde yalnızca bundan büyük açılış boşlukları


def bolunme_onar(df: pd.DataFrame) -> tuple[pd.DataFrame, list[dict]]:
    """Fiyat limitinin ötesindeki açılış boşluklarını kurumsal işlem sayıp geçmişi düzeltir.

    Oran açılış boşluğudur (Open_t / Close_t-1): yeni taban fiyat o günün açılışına yansır;
    tahminin hatası en fazla o geceki gerçek piyasa hareketi kadardır. Olay gününden önceki
    tüm fiyatlar oranla çarpılır, hacim bölünür (TL cinsinden işlem hacmi korunur).
    Döner: (onarılmış tablo, [{tarih, oran}]).
    """
    out = df.copy()
    events = []
    prev_close = out["Close"].shift(1)
    close_change = out["Close"] / prev_close - 1
    open_gap = out["Open"] / prev_close - 1
    is_event = ((close_change <= SPLIT_DOWN_CLOSE) & (open_gap <= SPLIT_DOWN_OPEN)) | (open_gap >= SPLIT_UP_OPEN)
    for date in out.index[is_event.fillna(False)]:
        ratio = float(1 + open_gap[date])
        before = out.index < date
        out.loc[before, OHLC] = out.loc[before, OHLC] * ratio
        out.loc[before, "Volume"] = out.loc[before, "Volume"] / ratio
        events.append({"tarih": date, "oran": ratio})
    return out, events


def girdi(df: pd.DataFrame) -> pd.DataFrame:
    """Open/High/Low/Close/Volume sütunlu, tarih indeksli, bölünme onarımlı günlük tablo."""
    out = df[OHLC + ["Volume"]].astype(float).copy()
    out.columns.name = None
    index = pd.DatetimeIndex(out.index)
    if index.tz is not None:
        index = index.tz_localize(None)
    out.index = index
    out = out[~out.index.duplicated(keep="last")].sort_index()
    out["Volume"] = out["Volume"].fillna(0.0)
    out = out.dropna(subset=OHLC)
    return bolunme_onar(out)[0]


def haftalik(df: pd.DataFrame) -> pd.DataFrame:
    """Günlük OHLCV'den cuma kapanışlı haftalık barlar (TradingView'in haftalık mumu gibi)."""
    h = df.resample("W-FRI").agg({"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"})
    return h.dropna(subset=["Close"])


def analiz(df: pd.DataFrame, vade: str) -> pd.DataFrame | None:
    """Vadenin barları + Alım 1.2 sütunları + Satım 1.2 sütunları ('s_' önekli); veri azsa None."""
    bars = girdi(df)
    if vade == ORTA:
        bars = haftalik(bars)
    if len(bars) < MIN_BARS[vade]:
        return None
    return pd.concat([bars, bluetsman.compute(bars), bluetsman.compute_sell(bars).add_prefix(SATIS_ONEKI)], axis=1)


def hafta_tamamlandi(son_gunluk: pd.Timestamp, son_hafta: pd.Timestamp) -> bool:
    """Haftalık son bar (W-FRI etiketi) tamamlandı mı: etiket son günlük tarihten sonra değilse."""
    return pd.Timestamp(son_hafta) <= pd.Timestamp(son_gunluk)


def _once(sonuc: pd.DataFrame, tarih) -> int:
    return len(sonuc) - 1 - sonuc.index.get_loc(tarih)


def satis_turu(satir: pd.Series) -> tuple[str, str] | None:
    """Bir barın satış sinyali türü: ('sat', 'SAT') / ('kar_al', 'KAR AL') ya da None."""
    for tur, ad in SATIS_TURLERI:
        if bool(satir[SATIS_ONEKI + tur]):
            return tur, ad
    return None


def alim_sinyalleri(sonuc: pd.DataFrame, son_bar: int) -> list[dict]:
    """Son `son_bar` bardaki Alım 1.2 sinyalleri, en yeni önce.

    Her biri: once (kaç bar önce, 0 = son bar), tarih, skor, fiyat (sinyal kapanışı),
    degisim (sinyal kapanışından son kapanışa %).
    """
    son_kapanis = float(sonuc["Close"].iloc[-1])
    pencere = sonuc.iloc[-son_bar:]
    return [
        {"once": _once(sonuc, tarih), "tarih": tarih, "skor": float(satir["score"]),
         "fiyat": float(satir["Close"]), "degisim": (son_kapanis / float(satir["Close"]) - 1) * 100}
        for tarih, satir in pencere[pencere["buy_signal"].astype(bool)].iloc[::-1].iterrows()
    ]


def satis_sinyalleri(sonuc: pd.DataFrame, son_bar: int) -> list[dict]:
    """Son `son_bar` bardaki KAR AL / SAT sinyalleri, en yeni önce: once, tarih, tur, ad, skor, fiyat."""
    pencere = sonuc.iloc[-son_bar:]
    sinyaller = []
    for tarih, satir in pencere.iloc[::-1].iterrows():
        tur = satis_turu(satir)
        if tur:
            sinyaller.append({"once": _once(sonuc, tarih), "tarih": tarih, "tur": tur[0], "ad": tur[1],
                              "skor": float(satir[SATIS_ONEKI + "sell_score"]), "fiyat": float(satir["Close"])})
    return sinyaller


def son_alim(sonuc: pd.DataFrame, son_bar: int) -> dict | None:
    sinyaller = alim_sinyalleri(sonuc, son_bar)
    return sinyaller[0] if sinyaller else None


def son_satis(sonuc: pd.DataFrame, son_bar: int) -> dict | None:
    sinyaller = satis_sinyalleri(sonuc, son_bar)
    return sinyaller[0] if sinyaller else None


def acik_alim(sonuc: pd.DataFrame, son_bar: int) -> dict | None:
    """Son `son_bar` bardaki en yeni alım sinyali, ardından satış sinyali gelmediyse (yoksa None)."""
    alim = son_alim(sonuc, son_bar)
    satis = son_satis(sonuc, son_bar)
    if alim is None or (satis is not None and satis["once"] < alim["once"]):
        return None
    return alim


# ---------------------------------------------------------------------------
# Günün adayı (günlük): Alım 1.2'nin kesişim dışındaki 7 koşulu + skor eşiği
# ---------------------------------------------------------------------------
# Alım 1.2 sinyali ortalama 5-6 işlem gününde bir çıktığı için, sinyal olmayan günlerde de bakılacak
# bir aday gösterilir. Kural Mehmet'in seçimiyle (2026-11-28) geçmiş ölçümdeki V7'dir: 3 günlük
# dönemlerin ~%94'ünde aday çıkar; seçilen hisse geçmişte BIST 100 ortalamasından iyi gitmedi.

ADAY_MIN_SKOR = 70
ADAY_KOSULLARI = tuple(c for c in bluetsman.CONDITIONS if c != "ema_cross")


def aday_mi(sonuc: pd.DataFrame) -> pd.Series:
    """Her bar için: kesişim dışındaki 7 koşul sağlanıyor ve Alım 1.2 skoru en az 70."""
    return sonuc[list(ADAY_KOSULLARI)].astype(bool).all(axis=1) & (sonuc["score"] >= ADAY_MIN_SKOR)


def gunun_adaylari(sonuclar: dict[str, pd.DataFrame], pencere: int = 3) -> list[dict]:
    """En yeni adaylar, skora göre (yüksekten düşüğe). Son barda aday yoksa geriye doğru `pencere` bara
    kadar bakılır; böylece en az `pencere` günde bir aday gösterilir.

    Her biri: kod, skor, kosul (8 koşuldan kaçı), once (kaç bar önce), fiyat (aday günü kapanışı),
    degisim (o günden son kapanışa %).
    """
    isaretler = {kod: aday_mi(s) for kod, s in sonuclar.items()}
    for once in range(pencere):
        adaylar = []
        for kod, sonuc in sonuclar.items():
            if len(sonuc) <= once or not bool(isaretler[kod].iloc[-1 - once]):
                continue
            satir = sonuc.iloc[-1 - once]
            adaylar.append({
                "kod": kod, "skor": float(satir["score"]), "once": once,
                "kosul": int(sum(bool(satir[c]) for c in bluetsman.CONDITIONS)),
                "fiyat": float(satir["Close"]),
                "degisim": (float(sonuc["Close"].iloc[-1]) / float(satir["Close"]) - 1) * 100,
            })
        if adaylar:
            return sorted(adaylar, key=lambda a: a["skor"], reverse=True)
    return []


def yakin_adaylar(sonuclar: dict[str, pd.DataFrame]) -> list[dict]:
    """Son 3 günde tam aday yoksa: bugün trendi yukarı olan (fiyat > EMA 34, EMA 13 > EMA 34, Supertrend
    yukarı) hisseler, aday koşullarından en çoğunu sağlayan ve skoru en yüksek olan önce. Trendi yukarı
    hisse yoksa tüm hisseler skora göre. Böylece her gün en az bir aday gösterilir. Her biri
    gunun_adaylari ile aynı alanlar + yakin=True."""
    satirlar = []
    for kod, sonuc in sonuclar.items():
        son = sonuc.iloc[-1]
        satirlar.append({
            "kod": kod, "skor": float(son["score"]), "once": 0, "yakin": True,
            "kosul": int(sum(bool(son[c]) for c in bluetsman.CONDITIONS)),
            "aday_kosul": int(sum(bool(son[c]) for c in ADAY_KOSULLARI)),
            "trend": bool(son["price_above"]) and bool(son["supertrend"]) and float(son["ema_fast"]) > float(son["ema_slow"]),
            "fiyat": float(son["Close"]), "degisim": 0.0,
        })
    trendli = [s for s in satirlar if s["trend"]] or satirlar
    return sorted(trendli, key=lambda s: (s["aday_kosul"], s["skor"]), reverse=True)


def aday_gecmisi(sonuclar: dict[str, pd.DataFrame], horizon: int = 10) -> dict:
    """Kural geçmişte her gün en yüksek skorlu adayı seçseydi: ertesi gün açılıştan `horizon` bar
    sonraki kapanışa getiri. Döner: secim (sonuçlanan gün sayısı), arti_pct (artıda kapananların %'si),
    ortalama (%)."""
    skor = pd.DataFrame({k: s["score"].where(aday_mi(s)) for k, s in sonuclar.items()})
    acilis = pd.DataFrame({k: s["Open"] for k, s in sonuclar.items()}).reindex(skor.index)
    kapanis = pd.DataFrame({k: s["Close"] for k, s in sonuclar.items()}).reindex(skor.index)
    getiri = (kapanis.shift(-horizon) / acilis.shift(-1) - 1) * 100
    secili = skor.notna().any(axis=1)
    secim = skor[secili].fillna(-1).idxmax(axis=1)
    sonuc = pd.Series([getiri.at[t, kod] for t, kod in secim.items()], index=secim.index, dtype=float).dropna()
    if sonuc.empty:
        return {"secim": 0, "arti_pct": None, "ortalama": None}
    return {"secim": int(len(sonuc)), "arti_pct": float((sonuc > 0).mean() * 100), "ortalama": float(sonuc.mean())}


def sinyal_gecmisi(sonuc: pd.DataFrame, horizon: int = 10) -> pd.DataFrame:
    """Tüm alım ve satış sinyalleri (en yeni üstte): tur, skor, kapanış, `horizon` bar sonraki getiri %.

    Henüz `horizon` bar geçmemiş sinyallerde getiri NaN'dır. tur: 'alim', 'sat', 'kar_al'.
    """
    forward = (sonuc["Close"].shift(-horizon) / sonuc["Close"] - 1) * 100
    tur = pd.Series(None, index=sonuc.index, dtype=object)
    for t, _ in reversed(SATIS_TURLERI):
        tur[sonuc[SATIS_ONEKI + t].astype(bool)] = t
    tur[sonuc["buy_signal"].astype(bool)] = "alim"
    hits = tur.notna()
    skor = sonuc["score"].where(tur == "alim", sonuc[SATIS_ONEKI + "sell_score"])
    return pd.DataFrame({
        "tur": tur[hits], "score": skor[hits], "close": sonuc.loc[hits, "Close"], "forward_return": forward[hits],
    }).iloc[::-1]
