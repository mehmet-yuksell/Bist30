"""BIST Teknik Analiz Paneli — Streamlit giriş noktası.

Sayfa düzeni burada kurulur; sekmelerin içeriği tabs/, tasarım sistemi ve ortak
bileşenler ui/ altındadır. Hesaplama modülleri (indicators, signals, backtest, data)
arayüzden bağımsızdır.
"""

import streamlit as st

import takip
from config import BIST100_TICKERS
from data import load_all_bist_symbols
from tabs import hisse_detay, karsilastirma, tarama
from tabs import takip as takip_sekmesi
from ui import takip_deposu
from ui.components import DETAIL_PARAM, footer, header_html
from ui.controls import DETAY_HEDEF
from ui.format import fmt_date
from ui.styles import inject_styles
from ui.viewport import detect_device
from ui_text import (
    APP_TITLE,
    TAB_HISSE_DETAY,
    TAB_KARSILASTIRMA,
    TAB_TAKIP,
    TAB_TARAMA,
    VADE_LABEL,
    VADE_OPTIONS,
)

st.set_page_config(
    page_title=APP_TITLE,
    page_icon=":material/candlestick_chart:",
    layout="wide",
    initial_sidebar_state="collapsed",
)

inject_styles()
device = detect_device()

header = st.empty()
header.html(header_html())

SEKMELER = [
    f":material/grid_view: {TAB_TARAMA}",
    f":material/star: {TAB_TAKIP}",
    f":material/candlestick_chart: {TAB_HISSE_DETAY}",
    f":material/compare_arrows: {TAB_KARSILASTIRMA}",
]

# Hisse Detay'a geçiş: Tarama/Takip tablosunda satıra tıklama (DETAY_HEDEF) ya da telefon listesi ve
# kartlardaki hisse bağlantısı (?hisse=KOD&vade=...). Widget'lar oluşturulmadan önce ayarlanır.
hedef = st.session_state.pop(DETAY_HEDEF, None)
if DETAIL_PARAM in st.query_params:
    hedef = st.query_params[DETAIL_PARAM].strip().upper()
    if st.query_params.get("vade") in VADE_OPTIONS:
        st.session_state["vade"] = st.query_params["vade"]
    st.query_params.clear()
if hedef and hedef in load_all_bist_symbols():
    st.session_state["hd_ticker"] = hedef
    st.session_state["sekme"] = SEKMELER[2]

# Vade seçimi tüm sekmelerde geçerlidir; anahtar sayesinde oturum boyunca korunur.
st.session_state.setdefault("vade", "kisa")
vade = st.segmented_control(
    VADE_LABEL, options=list(VADE_OPTIONS), format_func=VADE_OPTIONS.get, required=True, key="vade",
) or "kisa"

# Takip listesi tarayıcıdan (localStorage) yüklenir; BIST 100 dışı takip hisseleri, Tarama ile
# Takip Listem'in paylaştığı tek toplu indirmeye eklenir (ikisi aynı kod listesini kullanır).
takip_listesi = takip_deposu.senkronize()
toplu_kodlar = tuple(BIST100_TICKERS) + takip.ekstra_kodlar(takip_listesi, BIST100_TICKERS)

# Sekmeler, okudukları verinin son işlem gününü buraya ekler; başlıkta gösterilir.
ctx = {"last_dates": [], "vade": vade, "tickers": toplu_kodlar}

# Tarama ilk sekmedir: Bluetsman alım/satım sinyali veren hisseler açılışta görünür. Sekmeler durum
# tutar (seçili sekme koddan ayarlanabilsin diye); yalnızca açık sekme çizilir.
tab1, tab_takip, tab2, tab3 = st.tabs(SEKMELER, key="sekme", on_change="rerun")

for tab, sekme in ((tab1, tarama), (tab_takip, takip_sekmesi), (tab2, hisse_detay), (tab3, karsilastirma)):
    if tab.open:
        with tab:
            sekme.render(device, ctx)

# Başlıktaki son veri tarihi: açık sekmenin okuduğu veri, yoksa bu oturumda en son görülen.
if ctx["last_dates"]:
    st.session_state["son_veri"] = max(ctx["last_dates"])
if st.session_state.get("son_veri") is not None:
    header.html(header_html(fmt_date(st.session_state["son_veri"])))

footer()
