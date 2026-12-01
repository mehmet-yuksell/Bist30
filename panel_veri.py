"""Panel verisi: ham Yahoo tablosundan Bluetsman v2 alım, satış ve STOP sinyalleri (arayüzden bağımsız).

- girdi: Yahoo'nun OHLCV tablosunu göstergelerin beklediği biçime getirir ve Yahoo'nun kaçırdığı
  ya da yanlış güne yazdığı bölünme/bedelsizleri onarır (bolunme_onar). Temettü düzeltmesi
  yapılmaz: TradingView'in varsayılan grafiği de yalnızca bölünmeye göre düzeltilmiştir, böylece
  sinyaller TradingView'de görülenle aynı fiyatlardan hesaplanır.
- Günlük vade günlük, haftalık vade haftalık (cuma kapanışlı) barlarla çalışır; iki gösterge de
  her iki vadede aynı Pine kurallarıyla hesaplanır. Haftalık son bar, haftanın son işlem günü
  kapanmadan tamamlanmış sayılmaz.
- Satış sinyalinin üç türü vardır: STOP (alış − 2 × ATR altında kapanış), SAT (satış skoru 70+) ve
  KAR AL (50-69; pozisyonu kapatmaz, pozisyon başına bir kez). Sinyaller pozisyon takibiyle üretilir:
  pozisyon açıkken yeni alım, pozisyon yokken satış sinyali çıkmaz (bluetsman.py).
"""

import pandas as pd

import bluetsman

KISA, ORTA = "kisa", "orta"
MIN_BARS = {KISA: 60, ORTA: 40}  # EMA 34 + ADX ısınması için en az bu kadar bar
TARAMA_BARLARI = {KISA: 500, ORTA: 260}  # analiz(kirp=True) sonucunda kalan son barlar (~2 / ~5 yıl)
# Pozisyon durumu geçmişe bağlıdır (açık pozisyon, KAR AL alındı mı); uzun geçmiş başlangıç etkisini siler.
GUNLUK_GECMIS = 2600
OHLC = ["Open", "High", "Low", "Close"]
SATIS_TURLERI = (("stop", "STOP"), ("sat", "SAT"), ("kar_al", "KAR AL"))  # öncelik sırası
SATIS_ONEKI = bluetsman.SELL_PREFIX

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


def analiz(df: pd.DataFrame, vade: str, kirp: bool = True) -> pd.DataFrame | None:
    """Vadenin barları + Bluetsman v2 sütunları (satış sütunları 's_' önekli); veri azsa None.

    Haftalık göstergeler verilen geçmişin tamamıyla, günlükler kirp=True iken son GUNLUK_GECMIS günle
    hesaplanır (kirp=False: tamamı). kirp=True ise yalnızca son TARAMA_BARLARI bar döner (tarama ve
    takip listesi için yeterli, sonraki hesaplar hızlı kalır).
    """
    return _analiz(girdi(df), vade, kirp)


def analizler(df: pd.DataFrame, kirp: bool = True) -> dict[str, pd.DataFrame | None]:
    """İki vade birden (girdi bir kez hazırlanır): {KISA: analiz, ORTA: analiz}."""
    gunluk = girdi(df)
    return {vade: _analiz(gunluk, vade, kirp) for vade in (KISA, ORTA)}


def _analiz(gunluk: pd.DataFrame, vade: str, kirp: bool) -> pd.DataFrame | None:
    if vade == ORTA:
        bars = haftalik(gunluk)
    else:
        bars = gunluk.iloc[-GUNLUK_GECMIS:] if kirp else gunluk
    if len(bars) < MIN_BARS[vade]:
        return None
    sonuc = pd.concat([bars, bluetsman.compute(bars)], axis=1)
    return sonuc.iloc[-TARAMA_BARLARI[vade]:] if kirp else sonuc


def hafta_tamamlandi(son_gunluk: pd.Timestamp, son_hafta: pd.Timestamp) -> bool:
    """Haftalık son bar (W-FRI etiketi) tamamlandı mı: etiket son günlük tarihten sonra değilse."""
    return pd.Timestamp(son_hafta) <= pd.Timestamp(son_gunluk)


def _once(sonuc: pd.DataFrame, tarih) -> int:
    return len(sonuc) - 1 - sonuc.index.get_loc(tarih)


def satis_turu(satir: pd.Series) -> tuple[str, str] | None:
    """Bir barın satış sinyali türü: ('stop', 'STOP') / ('sat', 'SAT') / ('kar_al', 'KAR AL') ya da None."""
    for tur, ad in SATIS_TURLERI:
        if bool(satir[SATIS_ONEKI + tur]):
            return tur, ad
    return None


def alim_sinyalleri(sonuc: pd.DataFrame, son_bar: int) -> list[dict]:
    """Son `son_bar` bardaki alım sinyalleri, en yeni önce.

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
    """Son `son_bar` bardaki STOP / SAT / KAR AL sinyalleri, en yeni önce: once, tarih, tur, ad, skor, fiyat,
    kz (pozisyonu kapatan sinyalde alıştan bu yana %, KAR AL'da o anki %)."""
    pencere = sonuc.iloc[-son_bar:]
    sinyaller = []
    for tarih, satir in pencere.iloc[::-1].iterrows():
        tur = satis_turu(satir)
        if tur:
            sinyaller.append({"once": _once(sonuc, tarih), "tarih": tarih, "tur": tur[0], "ad": tur[1],
                              "skor": float(satir[SATIS_ONEKI + "sell_score"]), "fiyat": float(satir["Close"]),
                              "kz": _kz(satir)})
    return sinyaller


def _kz(satir: pd.Series) -> float | None:
    deger = satir["cikis_kar_zarar"] if pd.notna(satir["cikis_kar_zarar"]) else satir["kar_zarar"]
    return float(deger) if pd.notna(deger) else None


def son_alim(sonuc: pd.DataFrame, son_bar: int) -> dict | None:
    sinyaller = alim_sinyalleri(sonuc, son_bar)
    return sinyaller[0] if sinyaller else None


def son_satis(sonuc: pd.DataFrame, son_bar: int) -> dict | None:
    sinyaller = satis_sinyalleri(sonuc, son_bar)
    return sinyaller[0] if sinyaller else None


def acik_alim(sonuc: pd.DataFrame, son_bar: int) -> dict | None:
    """Son `son_bar` bardaki en yeni alım sinyali, pozisyon hâlâ açıksa (STOP/SAT gelmediyse; yoksa None).

    Yeni alım yalnızca pozisyon boşken çıktığı için pencerdeki en yeni alım, açık pozisyonun alışıdır.
    """
    alim = son_alim(sonuc, son_bar)
    if alim is None or not bool(sonuc["pozisyonda"].iloc[-1]):
        return None
    return alim


# ---------------------------------------------------------------------------
# Sinyal tetiği: bir sonraki mumda alım sinyali için gereken kapanış ve hacim
# ---------------------------------------------------------------------------
# Sinyal, EMA 13'ün EMA 34'ü yukarı kestiği mumda alım skoru en az 50 ise oluşur; kesişimin hangi
# kapanışta olacağı bir önceki mumdan bellidir (EMA'lar doğrusal güncellenir). O fiyattan başlayarak
# birkaç adım yukarı denenir: sonraki mum o kapanışla ve ortalamanın biraz üstünde hacimle gelseydi
# sinyal oluşur muydu (gösterge aynen bluetsman.compute ile hesaplanır)? Pozisyon açıkken yeni alım
# sinyali çıkmadığı için o hisselerde tetik aranmaz.

TETIK_MAX_ARTIS = 0.05                       # bugünkü kapanıştan en fazla bu kadar yukarıdaki tetikler
TETIK_ADIMLARI = (0.0, 0.01, 0.02, 0.03, 0.04, 0.05)
TETIK_PAYI = 0.001                           # kesişimin kesin gerçekleşmesi için fiyata eklenen pay
TETIK_HACIM_KAT = 1.05                       # varsayılan sonraki mum hacmi: 20 mumluk ortalamanın bu katı
ZAYIF_ORAN = 0.5                             # bileşen puanının yarısından azını alıyorsa "zayıf"
YAKIN_SKOR_FARKI = 10                        # skor en fazla bu kadar eksikse "kesişime yakın, skor biraz düşük"


def kesisim_fiyati(ema_hizli: float, ema_yavas: float) -> float:
    """Sonraki kapanış bu fiyatın üstündeyse EMA 13, EMA 34'ün üstüne çıkar."""
    a_h = 2 / (bluetsman.EMA_FAST + 1)
    a_y = 2 / (bluetsman.EMA_SLOW + 1)
    return ((1 - a_y) * ema_yavas - (1 - a_h) * ema_hizli) / (a_h - a_y)


def gereken_hacim(hacim: pd.Series) -> float:
    """Sonraki mumun hacmi bundan büyükse, o mum dahil 20 mumluk ortalamanın 1,05 katını geçer."""
    m, n = TETIK_HACIM_KAT, bluetsman.VOLUME_LENGTH
    return m * float(hacim.iloc[-(n - 1):].sum()) / (n - m)


def _baslangic(sonuc: pd.DataFrame) -> float | None:
    """Kesişim için gereken kapanış (en az bugünkü kapanış); pozisyon açıksa, EMA 13 zaten üstteyse ya da
    %5'ten uzaksa None."""
    son = sonuc.iloc[-1]
    if bool(son["pozisyonda"]) or float(son["ema_fast"]) > float(son["ema_slow"]):
        return None
    kapanis = float(son["Close"])
    baslangic = max(kesisim_fiyati(float(son["ema_fast"]), float(son["ema_slow"])), kapanis) * (1 + TETIK_PAYI)
    return baslangic if baslangic / kapanis - 1 <= TETIK_MAX_ARTIS else None


def _sonraki_mum(sonuc: pd.DataFrame, fiyat: float, hacim: float) -> pd.Series:
    """Sonraki mum bu kapanış ve hacimle gelseydi göstergenin o mumdaki sonucu."""
    bars = sonuc[OHLC + ["Volume"]]
    kapanis = float(bars["Close"].iloc[-1])
    mum = pd.DataFrame({"Open": [kapanis], "High": [max(kapanis, fiyat)], "Low": [min(kapanis, fiyat)],
                        "Close": [fiyat], "Volume": [hacim]}, index=[bars.index[-1] + pd.offsets.BDay(1)])
    return bluetsman.compute(pd.concat([bars, mum])).iloc[-1]


def sinyal_tetigi(sonuc: pd.DataFrame) -> dict | None:
    """Bir sonraki mumda alım sinyali için gereken en düşük kapanış (adımlı arama) ve hacim.

    sonuc: analiz() çıktısı (günlük). Pozisyon açıksa, EMA 13 zaten EMA 34'ün üstündeyse ya da gereken
    fiyat %5'ten fazla yukarıdaysa None. Döner: fiyat, artis (oran), hacim, hacim_kat (20 mumluk
    ortalamaya göre), skor (o kapanışta beklenen alım skoru).
    """
    baslangic = _baslangic(sonuc)
    if baslangic is None:
        return None
    kapanis = float(sonuc["Close"].iloc[-1])
    hacim = gereken_hacim(sonuc["Volume"])
    for adim in TETIK_ADIMLARI:
        fiyat = baslangic * (1 + adim)
        if fiyat / kapanis - 1 > TETIK_MAX_ARTIS:
            break
        sim = _sonraki_mum(sonuc, fiyat, hacim * 1.01)
        if bool(sim["buy_signal"]):
            ortalama = float(sonuc["Volume"].iloc[-bluetsman.VOLUME_LENGTH:].mean())
            return {"fiyat": fiyat, "artis": fiyat / kapanis - 1, "hacim": hacim,
                    "hacim_kat": hacim / ortalama if ortalama else None, "skor": float(sim["score"])}
    return None


IKI_GUN_ADIMLARI = (0.0, 0.005, 0.01, 0.015, 0.02, 0.025, 0.03, 0.035, 0.04)  # günlük yükseliş oranları


def iki_gun_tetigi(sonuc: pd.DataFrame) -> dict | None:
    """Sinyal iki mum sonra mı: iki gün art arda aynı oranda (en fazla %4) yükselişte, 1. gün kesişim
    olmadan 2. gün alım sinyali oluşuyor mu (1. gün ortalama hacim, 2. gün gereken hacim)?

    Pozisyon açıksa, 1. gün kesişiyorsa (sinyal_tetigi'nin işi) ya da %4'lük iki yükselişle bile kesişim
    olmuyorsa None. Döner: oran (günlük yükseliş), fiyat1, fiyat2 (iki günün kapanışları), skor (2. gün
    beklenen skor).
    """
    son = sonuc.iloc[-1]
    ema_h, ema_y, kapanis = float(son["ema_fast"]), float(son["ema_slow"]), float(son["Close"])
    if bool(son["pozisyonda"]) or ema_h > ema_y:
        return None
    a_h, a_y = 2 / (bluetsman.EMA_FAST + 1), 2 / (bluetsman.EMA_SLOW + 1)
    en_fazla = 1 + IKI_GUN_ADIMLARI[-1]
    p1, p2 = kapanis * en_fazla, kapanis * en_fazla ** 2
    if a_h * p2 + (1 - a_h) * (a_h * p1 + (1 - a_h) * ema_h) <= a_y * p2 + (1 - a_y) * (a_y * p1 + (1 - a_y) * ema_y):
        return None
    bars = sonuc[OHLC + ["Volume"]]
    hacim = bars["Volume"].astype(float)
    n, m = bluetsman.VOLUME_LENGTH, TETIK_HACIM_KAT
    v1 = float(hacim.iloc[-n:].mean())
    v2 = m * (float(hacim.iloc[-(n - 2):].sum()) + v1) / (n - m) * 1.01
    gunler = [bars.index[-1] + pd.offsets.BDay(1), bars.index[-1] + pd.offsets.BDay(2)]
    for oran in IKI_GUN_ADIMLARI:
        p1, p2 = kapanis * (1 + oran), kapanis * (1 + oran) ** 2
        mumlar = pd.DataFrame({"Open": [kapanis, p1], "High": [p1, p2], "Low": [kapanis, p1],
                               "Close": [p1, p2], "Volume": [v1, v2]}, index=gunler)
        sim = bluetsman.compute(pd.concat([bars, mumlar]))
        if bool(sim["ema_cross"].iloc[-2]):
            return None
        if bool(sim["buy_signal"].iloc[-1]):
            return {"oran": oran, "fiyat1": p1, "fiyat2": p2, "skor": float(sim["score"].iloc[-1])}
    return None


def eksik_kosullar(sonuc: pd.DataFrame) -> dict | None:
    """Kesişim fiyatı %5 içinde ama o fiyatta (ortalamanın üstünde hacimle) alım skoru 50'ye ulaşmıyorsa:
    {fiyat, artis, skor (o fiyatta beklenen), eksik: [puanının yarısından azını alan bileşenler]}.
    Sinyal oluşuyorsa, pozisyon açıksa ya da kesişim uzaksa None."""
    baslangic = _baslangic(sonuc)
    if baslangic is None:
        return None
    sim = _sonraki_mum(sonuc, baslangic, gereken_hacim(sonuc["Volume"]) * 1.01)
    if bool(sim["buy_signal"]):
        return None
    eksik = [c for c in bluetsman.COMPONENTS if float(sim[f"f_{c}"]) < ZAYIF_ORAN]
    return {"fiyat": baslangic, "artis": baslangic / float(sonuc["Close"].iloc[-1]) - 1,
            "skor": float(sim["score"]), "eksik": eksik}


# ---------------------------------------------------------------------------
# Günün adayı (günlük): pozisyonu boş, kesişime yakın ve alım skoru yüksek hisseler
# ---------------------------------------------------------------------------
# Alım sinyali seyrek çıktığı için her gün bakılacak bir aday gösterilir. Kural (Mehmet'in seçimi,
# 2026-12-01): pozisyon boşken EMA 13 henüz EMA 34'ün altında, kesişim için gereken kapanış en fazla
# %3 yukarıda ve alım skoru en az 70. Kuralın geçmiş sonucu aday_gecmisi ile ölçülür.

ADAY_MIN_SKOR = 70
ADAY_MAX_UZAKLIK = 0.03
YAKIN_MAX_UZAKLIK = TETIK_MAX_ARTIS


def kesisim_uzakligi(sonuc: pd.DataFrame) -> pd.Series:
    """Her bar için: EMA 13, EMA 34'ün altındaysa kesişim için gereken kapanışın o barın kapanışından
    uzaklığı (oran, en az 0); EMA 13 üstteyse NaN."""
    a_h, a_y = 2 / (bluetsman.EMA_FAST + 1), 2 / (bluetsman.EMA_SLOW + 1)
    fiyat = ((1 - a_y) * sonuc["ema_slow"] - (1 - a_h) * sonuc["ema_fast"]) / (a_h - a_y)
    return (fiyat / sonuc["Close"] - 1).clip(lower=0).where(sonuc["ema_fast"] <= sonuc["ema_slow"])


def aday_mi(sonuc: pd.DataFrame) -> pd.Series:
    """Her bar için: pozisyon boş, kesişime en fazla %3 uzak ve alım skoru en az 70."""
    bos = ~sonuc["pozisyonda"].astype(bool)
    return bos & (kesisim_uzakligi(sonuc) <= ADAY_MAX_UZAKLIK) & (sonuc["score"] >= ADAY_MIN_SKOR)


def gunun_adaylari(sonuclar: dict[str, pd.DataFrame], pencere: int = 3) -> list[dict]:
    """En yeni adaylar, skora göre (yüksekten düşüğe). Son barda aday yoksa geriye doğru `pencere` bara
    kadar bakılır; böylece en az `pencere` günde bir aday gösterilir.

    Her biri: kod, skor, uzaklik (kesişim için gereken artış, oran), once (kaç bar önce), fiyat (aday günü
    kapanışı), degisim (o günden son kapanışa %).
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
                "uzaklik": float(kesisim_uzakligi(sonuc).iloc[-1 - once]),
                "fiyat": float(satir["Close"]),
                "degisim": (float(sonuc["Close"].iloc[-1]) / float(satir["Close"]) - 1) * 100,
            })
        if adaylar:
            return sorted(adaylar, key=lambda a: a["skor"], reverse=True)
    return []


def yakin_adaylar(sonuclar: dict[str, pd.DataFrame]) -> list[dict]:
    """Son 3 günde tam aday yoksa: bugün pozisyonu boş ve kesişime en fazla %5 uzak hisseler, skoru en
    yüksek önce; böyle hisse yoksa pozisyonu boş tüm hisseler skora göre. Her biri gunun_adaylari ile aynı
    alanlar (uzaklik kesişim uzaksa None) + yakin=True."""
    satirlar = []
    for kod, sonuc in sonuclar.items():
        son = sonuc.iloc[-1]
        if bool(son["pozisyonda"]):
            continue
        uzaklik = kesisim_uzakligi(sonuc).iloc[-1]
        satirlar.append({
            "kod": kod, "skor": float(son["score"]), "once": 0, "yakin": True,
            "uzaklik": None if pd.isna(uzaklik) else float(uzaklik),
            "fiyat": float(son["Close"]), "degisim": 0.0,
        })
    yakinlar = [s for s in satirlar if s["uzaklik"] is not None and s["uzaklik"] <= YAKIN_MAX_UZAKLIK]
    return sorted(yakinlar or satirlar, key=lambda s: s["skor"], reverse=True)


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
