"""Piyasa saatine göre güncel tutulan veri katmanı (data.py'nin üzerine, onu değiştirmeden).

- data.py'deki indirme fonksiyonları kendi 1 saatlik önbellekleriyle değil, `__wrapped__`
  ile doğrudan çağrılır; önbelleği burada tutulur ve anahtarı market.cache_slot'tur:
  seansta 15 dakikada bir, seans dışında bir sonraki açılışa kadar aynı veri.
- "Şimdi yenile" anahtara bir sayaç ekler (en fazla 2 dakikada bir, tüm kullanıcılar için).
- İndirme başarısız olursa ya da veri boş/eksik gelirse son başarılı veri döner (stale=True).
- Uzun geçmiş (2000'den bu yana) günde bir kez, hisse başına indirilip süreçte tutulur ve güncel
  verinin önüne eklenir (with_history). Satım 1.2'nin hacim koşulu son 20 satış sinyalinin
  ortalamasını kullandığı için TradingView'deki sonuç ancak uzun geçmişle tutar (bkz.
  bluetsman.signal_bar_volume). Uzun geçmiş inemezse güncel veriyle devam edilir, sonra yeniden denenir.
"""

import threading
import time
from collections import OrderedDict
from dataclasses import dataclass
from datetime import date, datetime

import pandas as pd
import streamlit as st

import market
from data import DataFetchError, get_multiple_price_histories, get_price_history

REFRESH_COOLDOWN_SECONDS = 120
MIN_BATCH_COVERAGE = 0.5  # 100 hissenin yarısından azı geldiyse indirme başarısız sayılır
MAX_SINGLE_FALLBACKS = 50
HISTORY_START = date(2000, 1, 1)  # Yahoo'da BIST günlük verisi en erken 2000'den başlar
HISTORY_RETRY_SECONDS = 600
HISTORY_CHUNK = 20
HISTORY_ATTEMPTS = 3       # ilk istek + iki tekrar (parça 20 -> 10 -> 5)
HISTORY_RETRY_PAUSE = 2.0  # tekrarlar arasında saniye
MAX_HISTORIES = 160  # BIST 100 + takip listeleri + Hisse Detay'da açılanlar (hisse başı ~0,3 MB)

_history_lock = threading.Lock()


@dataclass
class Feed:
    data: object
    fetched_at: datetime
    stale: bool
    history: int = 0  # uzun geçmişi eklenen hisse sayısı

    def age_minutes(self) -> int:
        return max(0, int((market.now() - self.fetched_at).total_seconds() // 60))

    @property
    def key(self) -> str:
        """Analiz önbellekleri için anahtar: veri zamanı ve uzun geçmişin durumu."""
        return f"{self.fetched_at.isoformat()}|{self.history}"


@st.cache_resource
def _state() -> dict:
    """Süreç genelinde paylaşılan durum: yenileme sayacı, son başarılı veriler ve uzun geçmiş."""
    return {"nonce": 0, "last_refresh": 0.0, "last_good": OrderedDict(),
            "history": OrderedDict(), "history_failed": {}}


def _key() -> str:
    return f"{market.cache_slot(market.now())}|{_state()['nonce']}"


@st.cache_data(max_entries=8, ttl=24 * 3600, show_spinner=False)  # takip listeleri farklı anahtar üretir
def _batch(tickers: tuple[str, ...], key: str) -> tuple[dict, datetime]:
    data = get_multiple_price_histories.__wrapped__(tickers)
    if len(data) < len(tickers) * MIN_BATCH_COVERAGE:
        raise DataFetchError(f"Yalnızca {len(data)}/{len(tickers)} hisse için veri geldi.")
    return data, market.now()


@st.cache_data(max_entries=64, ttl=24 * 3600, show_spinner=False)
def _single(ticker: str, start: date, end: date, key: str) -> tuple[pd.DataFrame, datetime]:
    return get_price_history.__wrapped__(ticker, start, end), market.now()


def _remember(store_key: tuple, data, fetched_at: datetime) -> None:
    last_good = _state()["last_good"]
    last_good[store_key] = (data, fetched_at)
    last_good.move_to_end(store_key)
    while len(last_good) > MAX_SINGLE_FALLBACKS:
        last_good.popitem(last=False)


def _fetch(store_key: tuple, loader) -> Feed:
    try:
        data, fetched_at = loader(_key())
    except DataFetchError:
        cached = _state()["last_good"].get(store_key)
        if cached is None:
            raise
        return Feed(cached[0], cached[1], stale=True)
    _remember(store_key, data, fetched_at)
    return Feed(data, fetched_at, stale=False)


def batch(tickers: tuple[str, ...]) -> Feed:
    """Tarama için tüm hisselerin günlük OHLCV verisi (sözlük), uzun geçmiş önüne eklenmiş."""
    feed = _fetch(("batch", tickers), lambda key: _batch(tickers, key))
    old = histories(tickers)
    if not old:
        return feed
    data = {t: with_history(df, old.get(t)) for t, df in feed.data.items()}
    return Feed(data, feed.fetched_at, feed.stale, history=len(old))


def histories(tickers: tuple[str, ...]) -> dict[str, pd.DataFrame]:
    """Hisselerin 2000'den bugüne günlük verisi; bugün indirilmemiş olanlar tek istekte indirilir.

    Yahoo'nun o an vermediği hisseler (ağ hatası, istek sınırı) eldeki eski geçmişle (yoksa geçmişsiz)
    döner ve HISTORY_RETRY_SECONDS sonra yeniden istenir.
    """
    state = _state()
    store: OrderedDict = state["history"]
    failed: dict = state["history_failed"]
    today = market.now().date()
    now = time.monotonic()
    with _history_lock:
        missing = tuple(
            t for t in tickers
            if (t not in store or store[t][0] != today) and now - failed.get(t, -HISTORY_RETRY_SECONDS) >= HISTORY_RETRY_SECONDS
        )
        if missing:
            fetched = _download_histories(missing)
            for t in missing:
                if t in fetched:
                    store[t] = (today, fetched[t])
                    store.move_to_end(t)
                    failed.pop(t, None)
                else:
                    failed[t] = now
            while len(store) > MAX_HISTORIES:
                store.popitem(last=False)
        return {t: store[t][1] for t in tickers if t in store}


def _download_histories(tickers: tuple[str, ...]) -> dict[str, pd.DataFrame]:
    """Uzun geçmişi parçalarla indirir; gelmeyenleri kısa bir beklemeden sonra daha küçük parçalarla
    HISTORY_ATTEMPTS kez daha ister.

    Yahoo tek seferde 100 hissenin 26 yıllık verisini istenince bazen hisselerin yarısını boş döndürüyor
    (istek sınırı); parçalı istek ve tekrarlar bunu büyük ölçüde gideriyor.
    """
    fetched: dict[str, pd.DataFrame] = {}
    for attempt in range(HISTORY_ATTEMPTS):
        missing = [t for t in tickers if t not in fetched]
        if not missing:
            break
        if attempt:
            time.sleep(HISTORY_RETRY_PAUSE)
        chunk = max(1, HISTORY_CHUNK >> attempt)
        for i in range(0, len(missing), chunk):
            try:
                fetched.update(get_multiple_price_histories.__wrapped__(
                    tuple(missing[i:i + chunk]), start=HISTORY_START))
            except DataFetchError:
                continue
    return fetched


def with_history(recent: pd.DataFrame, old: pd.DataFrame | None) -> pd.DataFrame:
    """Güncel verinin önüne, ondan önceki günlerin uzun geçmişini ekler (çakışan günlerde güncel veri)."""
    if old is None or old.empty or recent.empty:
        return recent
    older = old.loc[old.index < recent.index[0], [c for c in recent.columns if c in old.columns]]
    return pd.concat([older, recent]) if len(older) else recent


def single(ticker: str, start: date, end: date) -> Feed:
    """Hisse Detay için tek hissenin ham günlük OHLCV verisi."""
    return _fetch(("single", ticker, start, end), lambda key: _single(ticker, start, end, key))


def request_refresh() -> int:
    """Önbelleği geçersiz kılar. Başarılıysa 0, bekleme süresi dolmadıysa kalan saniye."""
    state = _state()
    wait = REFRESH_COOLDOWN_SECONDS - (time.monotonic() - state["last_refresh"])
    if state["last_refresh"] and wait > 0:
        return int(wait) + 1
    state["nonce"] += 1
    state["last_refresh"] = time.monotonic()
    return 0
