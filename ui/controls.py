"""Sekmeler arasında ortak kullanılan form kontrolleri."""

from datetime import date, timedelta

import pandas as pd

import streamlit as st

from config import BIST100_TICKERS
from ui.components import callout
from ui_text import (
    DATE_BUTTON_LABEL,
    DATE_RANGE_INCOMPLETE,
    DATE_RANGE_INVALID,
    DATE_RANGE_LABEL,
    SYMBOL_NOT_IN_LIST,
)

MIN_DATE = date(2005, 1, 1)

# Hisse Detay'a geçiş: tablodaki satıra tıklanınca hedef hisse burada tutulur, sayfa yeniden
# çalışır ve app.py sekmeyi ve hisse seçimini sekmeler oluşturulmadan önce ayarlar (Streamlit,
# oluşturulmuş bir widget'ın değerinin aynı çalışmada değiştirilmesine izin vermez).
DETAY_HEDEF = "_detay_hedef"


def detaya_git(kod: str, tablo_sayaci: str) -> None:
    """Hisseyi Hisse Detay'da açar. Tablonun anahtarı değişsin diye sayaç artırılır: aksi halde
    seçili satır, sekmeye geri dönüldüğünde yeniden yönlendirme yapar."""
    st.session_state[DETAY_HEDEF] = kod
    st.session_state[tablo_sayaci] = st.session_state.get(tablo_sayaci, 0) + 1
    st.rerun(scope="app")


# Tabloda hem satır (soldaki işaret) hem hücre seçimi açıktır: herhangi bir hücreye tıklamak yeter.
TABLO_SECIMI = ["single-row", "single-cell"]


def secilen_kod(event, tablo: pd.DataFrame, sutun: str) -> str | None:
    """st.dataframe seçiminden (satır ya da hücre) hisse kodu; seçim yoksa None."""
    if event is None:
        return None
    secim = event.selection
    konumlar = list(secim.rows) + [satir for satir, _ in secim.cells]
    return str(tablo.iloc[konumlar[0]][sutun]) if konumlar else None


def symbol_formatter(all_stocks: dict[str, str]):
    def format_symbol(symbol: str) -> str:
        if symbol in all_stocks:
            return f"{symbol} — {all_stocks[symbol]}"
        return f"{symbol} {SYMBOL_NOT_IN_LIST}"

    return format_symbol


def display_name(symbol: str, all_stocks: dict[str, str]) -> str:
    """BIST 100 için okunaklı kısa ad, diğerleri için KAP'taki resmi unvan."""
    return BIST100_TICKERS.get(symbol) or all_stocks.get(symbol, "")


def date_range_popover(key: str, default_days: int):
    """Tarih aralığını varsayılan olarak kapalı bir açılır panelde toplar.

    Geçerli bir aralık seçildiyse (başlangıç, bitiş) döner; aksi halde kullanıcıya
    yönlendirici bir mesaj gösterip None döner.
    """
    today = date.today()
    with st.popover(DATE_BUTTON_LABEL, icon=":material/calendar_month:", width="content"):
        date_range = st.date_input(
            DATE_RANGE_LABEL,
            value=(today - timedelta(days=default_days), today),
            min_value=MIN_DATE,
            max_value=today,
            format="DD.MM.YYYY",
            key=key,
        )
    return date_range


def validate_date_range(date_range):
    if not isinstance(date_range, tuple) or len(date_range) != 2:
        callout("info", None, DATE_RANGE_INCOMPLETE)
        return None
    start_date, end_date = date_range
    if start_date >= end_date:
        callout("warn", None, DATE_RANGE_INVALID)
        return None
    return start_date, end_date
