"""Yahoo Finance üzerinden fiyat verisi çekme işlevleri."""

import csv
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import streamlit as st
import yfinance as yf

from config import YAHOO_SUFFIX
from ui_text import (
    ERROR_FX_UNAVAILABLE,
    ERROR_INCOMPLETE_DATA,
    ERROR_NETWORK,
    ERROR_NETWORK_BATCH,
    ERROR_NO_DATA,
    ERROR_NO_DATA_BATCH,
)

USDTRY_TICKER = "USDTRY=X"

BIST_ALL_CSV_PATH = Path(__file__).parent / "data" / "bist_all.csv"


class DataFetchError(Exception):
    """Kullanıcıya gösterilecek hazır Türkçe mesajı taşır."""


# Yahoo bazen son günü kapanışsız döndürüyor (Close NaN, açılış/yüksek/düşük/hacim dolu; ör.
# 30.10.2026 ve 27.11.2026). O günün kapanışı aynı anda Yahoo'nun hisse bilgisindeki son işlem
# fiyatında (regularMarketPrice) bulunur; tarihi satırla aynıysa kapanış oradan tamamlanır.
# Tamamlanamazsa satır atılır (kapanışı olmayan satır göstergelerde kullanılamaz).
FILL_WORKERS = 8


def _last_trade(yahoo_ticker: str) -> tuple[date, float] | None:
    """Yahoo'nun son işlem fiyatı ve tarihi (borsa saatine göre); alınamazsa None."""
    try:
        meta = yf.Ticker(yahoo_ticker).get_history_metadata()
        price = float(meta["regularMarketPrice"])
        when = pd.Timestamp(meta["regularMarketTime"])
    except Exception:
        return None
    if not price > 0:
        return None
    if when.tzinfo is None:
        when = when.tz_localize("UTC")
    return when.tz_convert(meta.get("exchangeTimezoneName") or "Europe/Istanbul").date(), price


def needs_close(df: pd.DataFrame) -> bool:
    """Son satırın kapanışı eksik ama günün diğer verisi (açılış) var mı."""
    return not df.empty and pd.isna(df["Close"].iloc[-1]) and pd.notna(df["Open"].iloc[-1])


def fill_last_close(df: pd.DataFrame, trade: tuple[date, float] | None) -> pd.DataFrame:
    """Kapanışı eksik son satırı, aynı güne ait son işlem fiyatıyla tamamlar."""
    if not needs_close(df) or trade is None:
        return df
    day, price = trade
    last = df.index[-1]
    if pd.Timestamp(last).date() != day:
        return df
    df = df.copy()
    for column in ("Close", "Adj Close"):
        if column in df.columns:
            df.loc[last, column] = price
    df.loc[last, "High"] = max(float(df.at[last, "High"]), price)
    df.loc[last, "Low"] = min(float(df.at[last, "Low"]), price)
    return df


def _complete_last_close(df: pd.DataFrame, yahoo_ticker: str) -> pd.DataFrame:
    return fill_last_close(df, _last_trade(yahoo_ticker)) if needs_close(df) else df


@st.cache_data(show_spinner=False)
def load_all_bist_symbols() -> dict[str, str]:
    """data/bist_all.csv dosyasından (KAP kaynaklı) tüm BIST sembollerini yükler.

    Sembol -> şirket adı eşlemesi döner. BIST 100 Tarama sekmesi bunu KULLANMAZ;
    sadece Hisse Detay ve Karşılaştırma'daki arama/seçim için kullanılır.
    Yahoo'da güncel verisi olmayanlar (yahoo_data != "1") listeye alınmaz; işaretler
    tools/update_yahoo_coverage.py ile güncellenir.
    """
    symbols: dict[str, str] = {}
    with open(BIST_ALL_CSV_PATH, encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            symbol = row["symbol"].strip()
            name = row["company_name"].strip()
            if symbol and name and row["yahoo_data"] == "1":
                symbols[symbol] = name
    return symbols


@st.cache_data(ttl=3600, show_spinner=False)
def get_price_history(ticker: str, start_date: date, end_date: date) -> pd.DataFrame:
    """Bir BIST hissesi için günlük OHLCV verisini döndürür (end_date dahildir)."""
    yahoo_ticker = f"{ticker}{YAHOO_SUFFIX}"

    try:
        df = yf.download(
            yahoo_ticker,
            start=start_date,
            end=end_date + timedelta(days=1),
            progress=False,
            auto_adjust=False,
        )
    except Exception as exc:
        raise DataFetchError(ERROR_NETWORK.format(ticker=ticker)) from exc

    if df is None or df.empty:
        raise DataFetchError(ERROR_NO_DATA.format(ticker=ticker))

    # yfinance tek hisse için de MultiIndex kolon döndürebiliyor (Price, Ticker).
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)

    # Son günün eksik kapanışı tamamlanır; kalan kapanışsız satırlar kullanılamaz (bkz. FILL_WORKERS üstü).
    df = _complete_last_close(df, yahoo_ticker).dropna(subset=["Close"])
    if df.empty:
        raise DataFetchError(ERROR_INCOMPLETE_DATA.format(ticker=ticker))

    return df


@st.cache_data(ttl=3600, show_spinner=False)
def get_adjusted_price_history(ticker: str, start_date: date, end_date: date) -> pd.DataFrame:
    """Sinyal Karnesi (backtest) için bedelsiz/temettü düzeltmeli OHLC verisi döndürür.

    Hisse Detay'daki mum grafiği kasıtlı olarak HAM (düzeltilmemiş) fiyatları kullanır —
    o günün gerçekte işlem gördüğü fiyatı göstermek için. Backtest ise gerçek getiriyi
    doğru hesaplamak için düzeltilmiş (auto_adjust=True) fiyat gerektirir; aksi halde bir
    bedelsiz sermaye artırımı günü, gerçekte yaşanmamış bir fiyat düşüşü/getirisi olarak
    hesaba katılır. Bu iki fonksiyonun ayrı olması bilinçli bir tasarım tercihidir.
    """
    yahoo_ticker = f"{ticker}{YAHOO_SUFFIX}"

    try:
        df = yf.download(
            yahoo_ticker,
            start=start_date,
            end=end_date + timedelta(days=1),
            progress=False,
            auto_adjust=True,
        )
    except Exception as exc:
        raise DataFetchError(ERROR_NETWORK.format(ticker=ticker)) from exc

    if df is None or df.empty:
        raise DataFetchError(ERROR_NO_DATA.format(ticker=ticker))

    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)

    df = _complete_last_close(df, yahoo_ticker).dropna(subset=["Close"])
    if df.empty:
        raise DataFetchError(ERROR_INCOMPLETE_DATA.format(ticker=ticker))

    return df


@st.cache_data(ttl=3600, show_spinner=False)
def get_usdtry_rate(start_date: date, end_date: date) -> pd.Series:
    """USD/TL kapanış kuru serisini döndürür (TL/USD görünümü için)."""
    try:
        df = yf.download(
            USDTRY_TICKER,
            start=start_date,
            end=end_date + timedelta(days=1),
            progress=False,
            auto_adjust=False,
        )
    except Exception as exc:
        raise DataFetchError(ERROR_FX_UNAVAILABLE) from exc

    if df is None or df.empty:
        raise DataFetchError(ERROR_FX_UNAVAILABLE)

    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)

    rate = df["Close"].dropna()
    if rate.empty:
        raise DataFetchError(ERROR_FX_UNAVAILABLE)

    return rate


@st.cache_data(ttl=3600, show_spinner=False)
def get_multiple_price_histories(
    tickers: tuple[str, ...], period: str = "2y", start: date | None = None
) -> dict[str, pd.DataFrame]:
    """BIST 100 taraması için tüm hisselerin OHLCV verisini tek seferde çeker (start verilirse o günden)."""
    yahoo_tickers = [f"{t}{YAHOO_SUFFIX}" for t in tickers]

    try:
        raw = yf.download(
            yahoo_tickers,
            period=None if start else period,
            start=start,
            progress=False,
            auto_adjust=False,
            group_by="ticker",
        )
    except Exception as exc:
        raise DataFetchError(ERROR_NETWORK_BATCH) from exc

    if raw is None or raw.empty:
        raise DataFetchError(ERROR_NO_DATA_BATCH)

    frames: dict[str, pd.DataFrame] = {}
    for ticker, yahoo_ticker in zip(tickers, yahoo_tickers):
        try:
            frames[ticker] = raw[yahoo_ticker].dropna(how="all")
        except KeyError:
            continue

    # Son günü kapanışsız gelen hisselerin kapanışı paralel olarak tamamlanır (yalnızca onlar için istek atılır).
    eksik = [t for t, df in frames.items() if needs_close(df)]
    if eksik:
        with ThreadPoolExecutor(max_workers=FILL_WORKERS) as pool:
            trades = dict(zip(eksik, pool.map(lambda t: _last_trade(f"{t}{YAHOO_SUFFIX}"), eksik)))
        for t in eksik:
            frames[t] = fill_last_close(frames[t], trades[t])

    result: dict[str, pd.DataFrame] = {}
    for ticker, df in frames.items():
        df = df.dropna(subset=["Close"])
        if not df.empty:
            result[ticker] = df

    if not result:
        raise DataFetchError(ERROR_NO_DATA_BATCH)

    return result
