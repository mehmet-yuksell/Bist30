"""feed.py için testler: Yahoo hatasında son başarılı veriye dönüş ve yenileme sınırı.

Yahoo'ya gidilmez; data.py'nin indirme fonksiyonları sahte fonksiyonlarla değiştirilir.
"""

import sys
from pathlib import Path
from types import SimpleNamespace

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import feed
from data import DataFetchError


@pytest.fixture(autouse=True)
def fresh_state(monkeypatch):
    monkeypatch.setattr(feed, "HISTORY_RETRY_PAUSE", 0)
    feed._state.clear()
    feed._batch.clear()
    feed._single.clear()
    yield
    feed._state.clear()


def _fake(func):
    return SimpleNamespace(__wrapped__=func)


def test_batch_falls_back_to_last_good_data(monkeypatch):
    tickers = ("AAA", "BBB")
    good = {t: pd.DataFrame({"Close": [1.0]}) for t in tickers}
    monkeypatch.setattr(feed, "get_multiple_price_histories", _fake(lambda t, **_: good))
    first = feed.batch(tickers)
    assert not first.stale

    def broken(_, **__):
        raise DataFetchError("ağ hatası")

    monkeypatch.setattr(feed, "get_multiple_price_histories", _fake(broken))
    feed.request_refresh()  # yeni anahtar: önbellekten değil, yeniden indirilir
    second = feed.batch(tickers)

    assert second.stale
    assert second.data is not None and set(second.data) == set(tickers)
    assert second.fetched_at == first.fetched_at


def test_partial_batch_counts_as_failure(monkeypatch):
    tickers = tuple(f"T{i}" for i in range(10))
    monkeypatch.setattr(feed, "get_multiple_price_histories",
                        _fake(lambda t, **_: {"T0": pd.DataFrame({"Close": [1.0]})}))
    with pytest.raises(DataFetchError):  # önceki başarılı veri yok -> hata yukarı çıkar
        feed.batch(tickers)


def test_single_without_previous_data_raises(monkeypatch):
    def broken(*_):
        raise DataFetchError("veri yok")

    monkeypatch.setattr(feed, "get_price_history", _fake(broken))
    with pytest.raises(DataFetchError):
        feed.single("THYAO", pd.Timestamp("2025-01-01").date(), pd.Timestamp("2026-01-01").date())


def test_refresh_is_rate_limited():
    assert feed.request_refresh() == 0
    wait = feed.request_refresh()
    assert 0 < wait <= feed.REFRESH_COOLDOWN_SECONDS
    assert feed._state()["nonce"] == 1


def _gunluk(baslangic: str, gun: int, deger: float) -> pd.DataFrame:
    return pd.DataFrame({"Close": deger, "Volume": 1.0}, index=pd.bdate_range(baslangic, periods=gun))


def test_history_is_prepended_without_overlap():
    guncel = _gunluk("2026-01-05", 5, 2.0)
    eski = _gunluk("2025-12-01", 40, 1.0)
    birlesik = feed.with_history(guncel, eski)
    assert birlesik.index.is_monotonic_increasing and not birlesik.index.duplicated().any()
    assert birlesik.index[0] == eski.index[0]
    assert (birlesik.loc[guncel.index, "Close"] == 2.0).all()  # çakışan günlerde güncel veri
    assert feed.with_history(guncel, None) is guncel


def test_history_downloaded_once_per_day_and_merged_into_batch(monkeypatch):
    calls = []
    guncel = {t: _gunluk("2026-01-05", 5, 2.0) for t in ("AAA", "BBB")}

    def indir(tickers, **kw):
        if "start" in kw:
            calls.append(tickers)
            return {"AAA": _gunluk("2025-12-01", 40, 1.0)}  # BBB için Yahoo geçmiş vermedi
        return guncel

    monkeypatch.setattr(feed, "get_multiple_price_histories", _fake(indir))
    first = feed.batch(("AAA", "BBB"))
    assert first.history and len(first.data["AAA"]) > 5 and len(first.data["BBB"]) == 5
    feed.batch(("AAA", "BBB"))
    # Gelmeyen BBB aynı çağrıda iki kez daha istenir; sonra ne AAA (bugün indi) ne BBB (10 dk dolmadı) istenir
    assert calls == [("AAA", "BBB"), ("BBB",), ("BBB",)]
    assert first.key != feed.Feed(first.data, first.fetched_at, False).key


def test_history_failure_waits_before_retry(monkeypatch):
    calls = []

    def indir(tickers, **kw):
        if "start" in kw:
            calls.append(tickers)
            raise DataFetchError("ağ hatası")
        return {"AAA": _gunluk("2026-01-05", 5, 2.0)}

    monkeypatch.setattr(feed, "get_multiple_price_histories", _fake(indir))
    first = feed.batch(("AAA",))
    assert not first.history and len(first.data["AAA"]) == 5  # geçmişsiz devam
    feed.batch(("AAA",))
    assert len(calls) == feed.HISTORY_ATTEMPTS  # ilk çağrıdaki tekrarlar; 10 dk dolmadan yeniden denenmez
