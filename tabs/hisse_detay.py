"""Hisse Detay sekmesi: hero, mum grafiği, Bluetsman v2 alım/satış durumu, Teknik Özet, Sinyal Karnesi."""

from datetime import timedelta

import pandas as pd
import streamlit as st

import bluetsman
import feed
import market
import panel_veri as pv
import tahmin
from backtest import run_buy_and_hold, run_macd_strategy, run_rsi_strategy, run_sma_cross_strategy
from data import (
    DataFetchError,
    get_adjusted_price_history,
    get_usdtry_rate,
    load_all_bist_symbols,
)
from indicators import bollinger_bands, ema, macd, rsi, sma
from signals import (
    RSI_OVERBOUGHT,
    RSI_OVERSOLD,
    _last_crossover,
    describe_golden_death_cross,
    describe_macd_cross,
    describe_price_vs_ma,
    describe_rsi,
)
from ui import charts
from ui import theme as t
from ui.components import (
    badge,
    callout,
    error_state,
    hero,
    legend,
    metric_html,
    section_title,
    score_card,
    skeleton_html,
    stat_strip,
    strategy_cards,
    subtitle,
    summary_rows,
)
from ui.controls import date_range_popover, display_name, symbol_formatter, validate_date_range
from ui.format import arrow, direction, fmt_compact, fmt_date, fmt_num, fmt_pct, fmt_price
from ui.viewport import MOBILE
from ui_text import (
    BACKTEST_DISCLAIMER,
    BACKTEST_INSUFFICIENT_SAMPLE,
    BADGE_DEATH_CROSS,
    BADGE_GOLDEN_CROSS,
    BADGE_INSUFFICIENT,
    BADGE_MACD_ABOVE,
    BADGE_MACD_BELOW,
    BADGE_MACD_CROSS_DOWN,
    BADGE_MACD_CROSS_UP,
    BADGE_PRICE_ABOVE_BOTH,
    BADGE_PRICE_BELOW_BOTH,
    BADGE_PRICE_MIXED,
    BADGE_RSI_NEUTRAL,
    BADGE_RSI_OVERBOUGHT,
    BADGE_RSI_OVERSOLD,
    BADGE_SMA_ABOVE,
    BADGE_SMA_BELOW,
    BL_CAPTION,
    BL_COL_CLOSE,
    BL_COL_DATE,
    BL_COL_FORWARD,
    BL_COL_KIND,
    BL_COL_SCORE,
    BL_HISTORY_CAPTION,
    BL_HISTORY_EMPTY,
    BL_HISTORY_SUMMARY,
    BL_HISTORY_TITLE,
    BL_ITEM_LABELS,
    BL_KIND_LABELS,
    BL_MET,
    BL_POSITION_NONE,
    BL_POSITION_OPEN,
    BL_POSITION_OPEN_KAR_AL,
    BL_SCORE_LABEL,
    BL_STATUS_NONE,
    BL_STATUS_NO_DATA,
    BL_STATUS_RECENT,
    BL_STATUS_TODAY,
    BL_STATUS_TODAY_PROVISIONAL,
    BL_TITLE,
    BL_TRIGGER,
    BL_TRIGGER_MISSING,
    BL_TRIGGER_TWO,
    BT_CAPTION,
    BT_COST_HELP,
    BT_COST_LABEL,
    BT_ENTRY,
    BT_EQUITY_TITLE,
    BT_EXIT,
    BT_EXPANDER,
    BT_MAX_DRAWDOWN,
    BT_NEED_MORE_DATA,
    BT_NUM_TRADES,
    BT_PRICE_LEGEND,
    BT_SAMPLE_TITLE,
    BT_TAG_BENCHMARK,
    BT_TAG_BEST,
    BT_TAG_WORST,
    BT_TOTAL_RETURN,
    BT_TRADES_PICK,
    BT_TRADES_TITLE,
    BT_WIN_RATE,
    CHART_BL_SIGNAL,
    CHART_KAR_AL,
    CHART_SAT,
    CHART_STOP,
    CHART_SERIES_BL_FAST,
    CHART_SERIES_BL_SELL,
    CHART_SERIES_BL_SLOW,
    CHART_SERIES_BOLLINGER,
    CHART_SERIES_EMA20,
    CHART_SERIES_MACD,
    CHART_SERIES_SIGNAL,
    CHART_SERIES_SMA200,
    CHART_SERIES_SMA50,
    EXPLAIN_INDICATORS,
    EXPLANATIONS,
    HD_CURRENCY_LABEL,
    HD_EMPTY_BODY,
    HD_EMPTY_TITLE,
    HD_FX_ALIGN_FAILED,
    HD_INDICATORS_LABEL,
    HD_INDICATOR_BLUETSMAN,
    HD_INDICATOR_EMA5,
    HD_INDICATOR_OPTIONS,
    HD_TICKER_LABEL,
    HD_VIEW_LABEL,
    HD_VIEW_WINDOWS,
    HD_WEEKLY_INDICATORS,
    HERO_AS_OF,
    LIVE_STALE,
    METRIC_52W_HIGH,
    METRIC_52W_LOW,
    METRIC_PERIOD_HIGH,
    METRIC_PERIOD_LOW,
    METRIC_RSI,
    METRIC_VOLUME,
    ST_CARD_TITLE,
    ST_ITEM_LABELS,
    ST_RULE,
    ST_SCORE_LABEL,
    ST_STATUS_NONE,
    ST_STATUS_RECENT,
    ST_STATUS_TODAY,
    RISK_CAPTION,
    RISK_GROUP,
    RISK_GROUP_LABEL,
    RISK_LABEL,
    RISK_NOTE,
    RISK_TITLE,
    SUMMARY_CAPTION,
    SUMMARY_ROW_CROSS,
    SUMMARY_ROW_MACD,
    SUMMARY_ROW_PRICE_MA,
    SUMMARY_ROW_RSI,
    SUMMARY_TITLE,
    SYMBOL_HELP,
    SYMBOL_PLACEHOLDER,
    TS_PROVISIONAL_BADGE,
    VADE_BUGUN,
    VADE_ONCE,
    VADE_WEEK_NOTE,
)

CURRENCY_KEY = "hisse_detay_currency"
EXPANDER_ICON = ":material/help_outline:"
MIN_BACKTEST_ROWS = 210
MACD_CROSS_LOOKBACK = 5  # signals.describe_macd_cross ile aynı
SMA_CROSS_LOOKBACK = 10  # signals.describe_golden_death_cross ile aynı
SIGNAL_LOOKBACK = 10  # BIST 100 Tarama ile aynı
HISTORY_ROWS = 10
HISTORY_HORIZON = 10
RISK_SINIFI = {"dusuk": "ui-up", "orta": "", "yuksek": "ui-warn", "cok_yuksek": "ui-down"}
SELL_COLORS = {"sat": t.DOWN_TEXT, "kar_al": t.WARN, "stop": t.STOP}


# ---------------------------------------------------------------------------
# Veri hazırlığı
# ---------------------------------------------------------------------------

def _convert_to_usd(df: pd.DataFrame, start_date, end_date) -> tuple[pd.DataFrame, str]:
    """OHLC'yi göstergeler hesaplanmadan ÖNCE USD'ye çevirir (gerçek dolar bazlı göstergeler)."""
    try:
        fx_rate = get_usdtry_rate(start_date, end_date)
    except DataFetchError as exc:
        callout("warn", None, str(exc))
        return df, "TL"

    fx_aligned = fx_rate.reindex(df.index).ffill()
    valid_mask = fx_aligned.notna()
    converted = df.loc[valid_mask]
    fx_aligned = fx_aligned.loc[valid_mask]
    if converted.empty:
        callout("warn", None, HD_FX_ALIGN_FAILED)
        return df, "TL"

    converted = converted.copy()
    converted[["Open", "High", "Low", "Close"]] = converted[["Open", "High", "Low", "Close"]].div(
        fx_aligned, axis=0
    )
    return converted, "USD"


def _window_mask(index: pd.DatetimeIndex, view: str | None) -> pd.Series:
    days = HD_VIEW_WINDOWS.get(view) if view else None
    if not days:
        return pd.Series(True, index=index)
    return pd.Series(index >= index[-1] - pd.Timedelta(days=days), index=index)


# ---------------------------------------------------------------------------
# Hero ve Teknik Özet
# ---------------------------------------------------------------------------

def _render_hero(ticker: str, name: str, df: pd.DataFrame, rsi_series: pd.Series, currency: str) -> None:
    close = df["Close"]
    last_price = close.iloc[-1]
    prev_price = close.iloc[-2] if len(close) > 1 else last_price
    change_abs = last_price - prev_price
    change_pct = change_abs / prev_price * 100 if prev_price else 0.0

    cutoff = df.index[-1] - pd.Timedelta(days=365)
    has_full_year = df.index[0] <= cutoff
    window = df.loc[df.index >= cutoff] if has_full_year else df
    high_label, low_label = (METRIC_52W_HIGH, METRIC_52W_LOW) if has_full_year else (METRIC_PERIOD_HIGH, METRIC_PERIOD_LOW)

    last_rsi = rsi_series.iloc[-1]
    rsi_text, rsi_tone = _rsi_badge(last_rsi)

    sign = "+" if change_abs > 0 else ("−" if change_abs < 0 else "")
    metrics = [
        metric_html(high_label, fmt_price(window["High"].max(), currency)),
        metric_html(low_label, fmt_price(window["Low"].min(), currency)),
        metric_html(METRIC_VOLUME, fmt_compact(df["Volume"].iloc[-1])),
        metric_html(METRIC_RSI, fmt_num(last_rsi, 1), sub=badge(rsi_text, rsi_tone)),
    ]
    hero(
        ticker=ticker,
        name=name,
        price=fmt_price(last_price, currency),
        change_pct=change_pct,
        change_abs=f"{sign}{fmt_num(abs(change_abs))}",
        as_of=HERO_AS_OF.format(date=fmt_date(df.index[-1])),
        metrics=metrics,
    )


def _rsi_badge(value: float) -> tuple[str, str]:
    if pd.isna(value):
        return BADGE_INSUFFICIENT, "neutral"
    if value >= RSI_OVERBOUGHT:
        return BADGE_RSI_OVERBOUGHT, "warn"
    if value <= RSI_OVERSOLD:
        return BADGE_RSI_OVERSOLD, "warn"
    return BADGE_RSI_NEUTRAL, "neutral"


def _cross_badge(diff: pd.Series, lookback: int, labels: tuple[str, str, str, str]) -> tuple[str, str]:
    """labels: (yukarı kesişim, aşağı kesişim, üzerinde, altında)."""
    diff = diff.dropna()
    if len(diff) < 2:
        return BADGE_INSUFFICIENT, "neutral"
    cross = _last_crossover(diff, lookback)
    if cross == "up":
        return labels[0], "up"
    if cross == "down":
        return labels[1], "down"
    return (labels[2], "up") if diff.iloc[-1] > 0 else (labels[3], "down")


def _price_ma_badge(price: float, sma50: float, sma200: float) -> tuple[str, str]:
    if pd.isna(sma50) or pd.isna(sma200):
        return BADGE_INSUFFICIENT, "neutral"
    if price >= sma50 and price >= sma200:
        return BADGE_PRICE_ABOVE_BOTH, "up"
    if price < sma50 and price < sma200:
        return BADGE_PRICE_BELOW_BOTH, "down"
    return BADGE_PRICE_MIXED, "neutral"


def _render_teknik_ozet(close, sma50_series, sma200_series, rsi_series, macd_df) -> None:
    section_title(SUMMARY_TITLE, SUMMARY_CAPTION)

    last_price = close.iloc[-1]
    last_sma50 = sma50_series.iloc[-1]
    last_sma200 = sma200_series.iloc[-1]
    last_rsi = rsi_series.iloc[-1]

    macd_badge = _cross_badge(
        macd_df["macd"] - macd_df["signal"], MACD_CROSS_LOOKBACK,
        (BADGE_MACD_CROSS_UP, BADGE_MACD_CROSS_DOWN, BADGE_MACD_ABOVE, BADGE_MACD_BELOW),
    )
    sma_badge = _cross_badge(
        sma50_series - sma200_series, SMA_CROSS_LOOKBACK,
        (BADGE_GOLDEN_CROSS, BADGE_DEATH_CROSS, BADGE_SMA_ABOVE, BADGE_SMA_BELOW),
    )
    summary_rows([
        (SUMMARY_ROW_RSI, *_rsi_badge(last_rsi), describe_rsi(last_rsi)),
        (SUMMARY_ROW_MACD, *macd_badge, describe_macd_cross(macd_df)),
        (SUMMARY_ROW_PRICE_MA, *_price_ma_badge(last_price, last_sma50, last_sma200),
         describe_price_vs_ma(last_price, last_sma50, last_sma200)),
        (SUMMARY_ROW_CROSS, *sma_badge, describe_golden_death_cross(sma50_series, sma200_series)),
    ])


# ---------------------------------------------------------------------------
# Bluetsman v2
# ---------------------------------------------------------------------------

def _when(once: int, vade: str) -> str:
    return VADE_BUGUN[vade] if once == 0 else VADE_ONCE[vade].format(days=once)


def _render_signal_history(sonuc: pd.DataFrame, vade: str) -> None:
    history = pv.sinyal_gecmisi(sonuc, HISTORY_HORIZON)
    col_forward = BL_COL_FORWARD[vade].format(n=HISTORY_HORIZON)
    with st.expander(BL_HISTORY_TITLE, icon=":material/history:"):
        if history.empty:
            callout("empty", None, BL_HISTORY_EMPTY)
            return
        counts = history["tur"].value_counts()
        st.markdown(BL_HISTORY_SUMMARY.format(
            alim=int(counts.get("alim", 0)), kar_al=int(counts.get("kar_al", 0)), sat=int(counts.get("sat", 0)),
            stop=int(counts.get("stop", 0)),
        ))
        recent = history.iloc[:HISTORY_ROWS]
        forward = recent["forward_return"].to_numpy()
        # Değerler metin olarak verilir: Streamlit boş değerde Styler'ın na_rep'ini yok sayıp
        # "None" yazıyor. Renk yine sayısal değerden hesaplanır.
        table = pd.DataFrame({
            BL_COL_DATE: [fmt_date(d) for d in recent.index],
            BL_COL_KIND: [BL_KIND_LABELS[k] for k in recent["tur"]],
            BL_COL_SCORE: recent["score"].round().astype(int).to_numpy(),
            BL_COL_CLOSE: [fmt_num(v, 2) for v in recent["close"]],
            col_forward: ["—" if pd.isna(v) else f"{arrow(v)} {fmt_pct(v)}" for v in forward],
        })
        forward_colors = [
            f"color: {({'up': t.UP, 'down': t.DOWN_TEXT}).get(direction(v), t.TEXT_3)}; font-weight: 600"
            for v in forward
        ]

        st.dataframe(
            table.style.apply(lambda _: forward_colors, subset=[col_forward]),
            hide_index=True, width="stretch",
        )
        st.caption(BL_HISTORY_CAPTION[vade].format(n=HISTORY_HORIZON))


def _mark(oran: float) -> str:
    """Bileşenin aldığı puan oranı: tam ✓, kısmi ◐, hiç ✗."""
    return "✓" if oran >= 0.999 else "◐" if oran > 0 else "✗"


def _pozisyon_satiri(sonuc: pd.DataFrame, vade: str) -> str:
    last = sonuc.iloc[-1]
    if not bool(last["pozisyonda"]):
        return BL_POSITION_NONE
    alim = pv.son_alim(sonuc, len(sonuc))
    when = _when(alim["once"], vade).lower() if alim else "—"
    sablon = BL_POSITION_OPEN_KAR_AL if _kar_al_alindi(sonuc) else BL_POSITION_OPEN
    return sablon.format(price=fmt_num(last["alis_fiyati"], 2), when=when,
                         stop=fmt_num(last["stop_seviyesi"], 2), pl=fmt_pct(last["kar_zarar"]))


def _kar_al_alindi(sonuc: pd.DataFrame) -> bool:
    """Açık pozisyonda (son alımdan bu yana) KAR AL sinyali çıktı mı?"""
    alimlar = sonuc.index[sonuc["buy_signal"].astype(bool)]
    if not len(alimlar):
        return False
    return bool(sonuc.loc[alimlar[-1]:, pv.SATIS_ONEKI + "kar_al"].astype(bool).any())


def _render_alim_karti(sonuc: pd.DataFrame, vade: str, provisional: bool) -> None:
    last = sonuc.iloc[-1]
    alim = pv.son_alim(sonuc, SIGNAL_LOOKBACK)
    if alim and alim["once"] == 0:
        title = (BL_STATUS_TODAY_PROVISIONAL if provisional else BL_STATUS_TODAY[vade]).format(score=round(alim["skor"]))
    elif alim:
        title = BL_STATUS_RECENT.format(when=_when(alim["once"], vade).lower(), date=fmt_date(alim["tarih"]),
                                        score=round(alim["skor"]))
    else:
        title = BL_STATUS_NONE[vade].format(days=SIGNAL_LOOKBACK)
    satirlar = [BL_MET, _pozisyon_satiri(sonuc, vade)]
    if vade == pv.KISA:
        # Seans sürerken bugünkü mum için (son mum kapanmadı), değilse bir sonraki mum için
        kaynak = sonuc.iloc[:-1] if provisional else sonuc
        fiyat = float(last["Close"])
        tetik = pv.sinyal_tetigi(kaynak)
        eksik = None if tetik else pv.eksik_kosullar(kaynak)
        if tetik:
            satirlar.append(BL_TRIGGER[provisional].format(
                price=fmt_num(tetik["fiyat"], 2), pct=fmt_pct((tetik["fiyat"] / fiyat - 1) * 100),
                ratio=fmt_num(tetik["hacim_kat"], 2) if tetik["hacim_kat"] else "—"))
        elif eksik:
            satirlar.append(BL_TRIGGER_MISSING.format(
                price=fmt_num(eksik["fiyat"], 2), pct=fmt_pct((eksik["fiyat"] / fiyat - 1) * 100),
                score=fmt_num(eksik["skor"], 0),
                missing=", ".join(BL_ITEM_LABELS[k] for k in eksik["eksik"]) or "—"))
        elif iki := pv.iki_gun_tetigi(kaynak):
            satirlar.append(BL_TRIGGER_TWO[provisional].format(
                price=fmt_num(iki["fiyat2"], 2), pct=fmt_pct((iki["fiyat2"] / fiyat - 1) * 100),
                daily=fmt_pct(iki["oran"] * 100)))
    score_card(
        title=title,
        subtitle_lines=satirlar,
        score=float(last["score"]),
        score_label=BL_SCORE_LABEL,
        items=[(f"{_mark(float(last[f'f_{c}']))} {BL_ITEM_LABELS[c]}", float(last[f"p_{c}"]), bluetsman.MAX_POINTS[c])
               for c in bluetsman.COMPONENTS],
    )


def _render_satis_karti(sonuc: pd.DataFrame, vade: str, provisional: bool) -> None:
    last = sonuc.iloc[-1]
    on = pv.SATIS_ONEKI
    satis = pv.son_satis(sonuc, SIGNAL_LOOKBACK)
    if satis and satis["once"] == 0:
        title = ST_STATUS_TODAY[vade].format(ad=satis["ad"], score=round(satis["skor"]))
        if provisional:
            title += f" · {TS_PROVISIONAL_BADGE.lower()}"
    elif satis:
        title = ST_STATUS_RECENT.format(ad=satis["ad"], when=_when(satis["once"], vade).lower(),
                                        date=fmt_date(satis["tarih"]), score=round(satis["skor"]))
    else:
        title = ST_STATUS_NONE[vade].format(days=SIGNAL_LOOKBACK)
    score_card(
        title=title,
        subtitle_lines=[ST_RULE],
        score=float(last[on + "sell_score"]),
        score_label=ST_SCORE_LABEL,
        items=[(f"{_mark(float(last[f'{on}f_{c}']))} {ST_ITEM_LABELS[c]}", float(last[f"{on}p_{c}"]), m)
               for c, m in bluetsman.SELL_POINTS.items()],
        aria_label=ST_CARD_TITLE,
        # Renk yalnızca bugün sinyal varsa: SAT kırmızı, KAR AL turuncu, STOP mor (Pine'daki gibi); yoksa nötr
        color=SELL_COLORS.get(satis["tur"]) if satis and satis["once"] == 0 else t.TEXT_3,
    )


def _render_risk(df: pd.DataFrame) -> None:
    """Günlük barlardan 10 işlem günlük büyük düşüş ihtimali (tahmin.dusus_riski); vade seçiminden bağımsız."""
    risk = tahmin.son_risk(pv.girdi(df))
    if risk is None:
        return
    grup = tahmin.risk_grubu(risk)
    section_title(RISK_TITLE, RISK_CAPTION)
    stat_strip([
        metric_html(RISK_LABEL, fmt_pct(risk * 100, 0, signed=False), value_class=RISK_SINIFI[grup]),
        metric_html(RISK_GROUP_LABEL, RISK_GROUP[grup].capitalize(), value_class=RISK_SINIFI[grup]),
    ])
    st.caption(RISK_NOTE)


def _render_bluetsman(sonuc: pd.DataFrame | None, vade: str, provisional: bool) -> None:
    section_title(BL_TITLE, BL_CAPTION[vade])
    if sonuc is None:
        callout("info", None, BL_STATUS_NO_DATA)
        return
    _render_alim_karti(sonuc, vade, provisional)
    _render_satis_karti(sonuc, vade, provisional)
    _render_signal_history(sonuc, vade)


def _render_explanations(currency: str) -> None:
    """Tüm gösterge açıklamaları tek açılır kutuda (eskiden her gösterge için ayrı kutu vardı)."""
    with st.expander(EXPLAIN_INDICATORS, icon=EXPANDER_ICON):
        st.markdown(f"**Bluetsman alım sistemi** — {EXPLANATIONS['bluetsman']}")
        st.markdown(f"**Ortalamalar** — {EXPLANATIONS['sma_ema']}")
        st.markdown(f"**Bollinger Bantları** — {EXPLANATIONS['bollinger']}")
        st.markdown(f"**RSI** — {EXPLANATIONS['rsi']}")
        st.markdown(f"**MACD** — {EXPLANATIONS['macd']}")
        st.markdown(f"**Altın / ölüm kesişimi** — {EXPLANATIONS['golden_death_cross']}")
        if currency == "USD":
            st.markdown(f"**Dolar bazlı görünüm** — {EXPLANATIONS['usd_view']}")


# ---------------------------------------------------------------------------
# Sinyal Karnesi
# ---------------------------------------------------------------------------

@st.cache_data(ttl=3600, show_spinner=False)
def _run_backtests(ticker: str, start_date, end_date, cost_pct: float):
    """Düzeltilmiş fiyatla dört stratejiyi çalıştırır; aynı girdiler için önbellekten döner."""
    adj_df = get_adjusted_price_history(ticker, start_date, end_date)
    if len(adj_df) < MIN_BACKTEST_ROWS:
        return adj_df, None
    return adj_df, {
        "rsi": run_rsi_strategy(adj_df, cost_pct),
        "macd": run_macd_strategy(adj_df, cost_pct),
        "sma": run_sma_cross_strategy(adj_df, cost_pct),
        "buy_hold": run_buy_and_hold(adj_df, cost_pct),
    }


def _strategy_card_data(results: dict) -> list[dict]:
    ranked = sorted(results, key=lambda k: results[k].total_return_pct)
    worst, best = ranked[0], ranked[-1]
    cards = []
    for key, result in results.items():
        if key == best:
            tag, tag_text = "best", BT_TAG_BEST
        elif key == worst:
            tag, tag_text = "worst", BT_TAG_WORST
        elif key == "buy_hold":
            tag, tag_text = "benchmark", BT_TAG_BENCHMARK
        else:
            tag, tag_text = None, ""
        cards.append({
            "name": result.name,
            "total": result.total_return_pct,
            "total_label": BT_TOTAL_RETURN,
            "tag": tag,
            "tag_text": tag_text,
            "rows": [
                (BT_MAX_DRAWDOWN, fmt_pct(result.max_drawdown_pct)),
                (BT_NUM_TRADES, str(result.num_trades) if result.num_trades is not None else "—"),
                (BT_WIN_RATE, fmt_pct(result.win_rate_pct, 1, signed=False) if result.win_rate_pct is not None else "—"),
            ],
        })
    return cards


def _render_sinyal_karnesi(ticker: str, start_date, end_date, device: str) -> None:
    # Gelişmiş bölüm, varsayılan kapalı. Streamlit iç içe açılır kutuya izin vermediği için
    # içindeki açıklama düz metin olarak gösterilir.
    with st.expander(BT_EXPANDER, icon=":material/science:"):
        _render_sinyal_karnesi_body(ticker, start_date, end_date, device)


def _render_sinyal_karnesi_body(ticker: str, start_date, end_date, device: str) -> None:
    st.caption(BT_CAPTION)

    cost_pct = st.number_input(
        BT_COST_LABEL, min_value=0.0, max_value=5.0, value=0.1, step=0.05,
        help=BT_COST_HELP, key="bt_cost", width=260 if device != MOBILE else "stretch",
    )

    try:
        adj_df, results = _run_backtests(ticker, start_date, end_date, cost_pct)
    except DataFetchError as exc:
        error_state(str(exc), key="bt_retry")
        return

    if results is None:
        callout("info", None, BT_NEED_MORE_DATA)
        return

    strategy_cards(_strategy_card_data(results))

    insufficient = [
        BACKTEST_INSUFFICIENT_SAMPLE.format(name=results[key].name, count=results[key].num_trades)
        for key in ("rsi", "macd", "sma")
        if results[key].num_trades is not None and results[key].num_trades < 10
    ]
    if insufficient:
        callout("warn", BT_SAMPLE_TITLE, insufficient)

    subtitle(BT_EQUITY_TITLE)
    legend([
        (result.name, charts.STRATEGY_COLORS[key], "line") for key, result in results.items()
    ])
    charts.show_chart(charts.build_equity_curve_figure(results, device), device, key="bt_equity")

    subtitle(BT_TRADES_TITLE)
    strategy_choice = st.pills(
        BT_TRADES_PICK,
        options=["rsi", "macd", "sma"],
        format_func=lambda k: results[k].name,
        default="rsi",
        required=True,
        key="bt_strategy",
    ) or "rsi"
    legend([
        (BT_PRICE_LEGEND, t.MUTED_LINE, "line"),
        (BT_ENTRY, t.UP, "tri-up"),
        (BT_EXIT, t.DOWN, "tri-down"),
    ])
    charts.show_chart(
        charts.build_trade_markers_figure(adj_df["Close"], results[strategy_choice], device),
        device, key="bt_trades",
    )

    st.caption(EXPLANATIONS["backtest"])
    st.caption(BACKTEST_DISCLAIMER)


# ---------------------------------------------------------------------------
# Sekme
# ---------------------------------------------------------------------------

# Seans boyunca 15 dakikada bir yalnızca bu sekme yeniden çalışır (seçimler korunur).
@st.fragment(run_every=timedelta(minutes=market.REFRESH_MINUTES))
def render(device: str, ctx: dict) -> None:
    vade = ctx.get("vade", pv.KISA)
    all_stocks = load_all_bist_symbols()
    all_symbols = sorted(all_stocks.keys())
    default_ticker = "THYAO" if "THYAO" in all_stocks else all_symbols[0]

    # Varsayılan hisse oturum durumuyla verilir: Tarama/Takip tablosundan ya da bağlantıdan gelen
    # hisse (app.py) aynı anahtarı ayarlar; ayrıca index verilirse Streamlit uyarı gösterir.
    if st.session_state.get("hd_ticker") not in all_stocks:
        st.session_state["hd_ticker"] = default_ticker
    with st.container(horizontal=True, vertical_alignment="bottom", gap="small", key="hd_controls"):
        ticker_raw = st.selectbox(
            HD_TICKER_LABEL,
            options=all_symbols,
            format_func=symbol_formatter(all_stocks),
            placeholder=SYMBOL_PLACEHOLDER,
            key="hd_ticker",
            width="stretch",
        )
        date_range = date_range_popover("hd_dates", default_days=3 * 365)
    st.caption(SYMBOL_HELP.format(count=len(all_symbols)))

    if not ticker_raw or not ticker_raw.strip():
        callout("empty", HD_EMPTY_TITLE, HD_EMPTY_BODY.format(count=len(all_symbols)))
        return
    ticker = ticker_raw.strip().upper()

    dates = validate_date_range(date_range)
    if dates is None:
        return
    start_date, end_date = dates

    loading = st.empty()
    loading.html(skeleton_html("detail"))
    try:
        data = feed.single(ticker, start_date, end_date)
    except DataFetchError as exc:
        loading.empty()
        error_state(str(exc), key="hd_retry")
        return
    gecmis = feed.histories((ticker,)).get(ticker)
    loading.empty()
    df = data.data
    ctx["last_dates"].append(df.index[-1])
    if data.stale:
        callout("warn", None, LIVE_STALE.format(minutes=data.age_minutes()))

    # Bluetsman göstergeleri her zaman TL fiyatla (bölünme onarımlı, panel_veri.girdi) ve Tarama'daki
    # gibi 2000'den bu yana geçmişle hesaplanır; ekranda yalnızca seçilen tarih aralığı gösterilir.
    df_tl = df
    sonuc = pv.analiz(feed.with_history(df_tl, gecmis), vade, kirp=False)
    if sonuc is not None:
        sonuc = sonuc[sonuc.index >= pd.Timestamp(start_date)]
        sonuc = sonuc if len(sonuc) else None
    hafta_yarim = vade == pv.ORTA and sonuc is not None and not pv.hafta_tamamlandi(df_tl.index[-1], sonuc.index[-1])
    provisional = market.provisional(market.now(), df_tl.index[-1].date()) or hafta_yarim

    # Para birimi anahtarı grafik araç çubuğunda durur; hero ondan önce çizildiği için
    # seçili değer oturum durumundan okunur (anahtara tıklamak sayfayı yeniden çalıştırır).
    currency = st.session_state.get(CURRENCY_KEY) or "TL"
    currency_label = "TL"
    if currency == "USD":
        df, currency_label = _convert_to_usd(df, start_date, end_date)

    # Hero ve Teknik Özet günlük; grafik haftalık vadede haftalık mumlardır.
    close = df["Close"]
    sma50_series = sma(close, 50)
    sma200_series = sma(close, 200)
    rsi_series = rsi(close, 14)
    macd_df = macd(close)

    _render_hero(ticker, display_name(ticker, all_stocks), df, rsi_series, currency_label)

    with st.container(horizontal=True, gap="medium", key="hd_toolbar"):
        view = st.segmented_control(
            HD_VIEW_LABEL, options=list(HD_VIEW_WINDOWS),
            default="3A" if device == MOBILE else "1Y", key="hd_view",
        )
        st.segmented_control(HD_CURRENCY_LABEL, options=["TL", "USD"], default="TL", key=CURRENCY_KEY)
        indicators = st.pills(
            HD_INDICATORS_LABEL, options=HD_INDICATOR_OPTIONS, selection_mode="multi",
            default=[HD_INDICATOR_BLUETSMAN], key="hd_indicators",
        ) or []

    grafik = df if vade == pv.KISA else pv.haftalik(df[["Open", "High", "Low", "Close", "Volume"]])
    if vade == pv.ORTA:
        st.caption(HD_WEEKLY_INDICATORS + (" " + VADE_WEEK_NOTE if hafta_yarim else ""))
    g_close = grafik["Close"]
    mask = _window_mask(grafik.index, view)
    show_bluetsman = HD_INDICATOR_BLUETSMAN in indicators
    overlays = {
        "sma50": sma(g_close, 50)[mask] if "SMA 50" in indicators else None,
        "sma200": sma(g_close, 200)[mask] if "SMA 200" in indicators else None,
        "ema20": ema(g_close, 20)[mask] if "EMA 20" in indicators else None,
        "bollinger": bollinger_bands(g_close, 20)[mask] if "Bollinger" in indicators else None,
        # Dolar görünümünde EMA'lar dolar fiyatından çizilir; sinyal barları TL hesabından gelir.
        "bl_fast": ema(g_close, bluetsman.EMA_FAST)[mask] if show_bluetsman else None,
        "bl_slow": ema(g_close, bluetsman.EMA_SLOW)[mask] if show_bluetsman else None,
        "bl_sell": ema(g_close, bluetsman.SELL_EMA_FAST)[mask] if HD_INDICATOR_EMA5 in indicators else None,
    }
    markers = {}
    if show_bluetsman and sonuc is not None:
        visible = sonuc.reindex(grafik.index)[mask]
        on = pv.SATIS_ONEKI
        markers = {
            "signal_scores": visible.loc[visible["buy_signal"].eq(True), "score"],
            "kar_al_scores": visible.loc[visible[on + "kar_al"].eq(True), on + "sell_score"],
            "sat_scores": visible.loc[visible[on + "sat"].eq(True), on + "sell_score"],
            "stop_scores": visible.loc[visible[on + "stop"].eq(True), on + "sell_score"],
        }
    legend_items = [
        (name, charts.OVERLAY_COLORS[key], "line")
        for key, name in (
            ("bl_fast", CHART_SERIES_BL_FAST), ("bl_slow", CHART_SERIES_BL_SLOW), ("bl_sell", CHART_SERIES_BL_SELL),
            ("sma50", CHART_SERIES_SMA50), ("sma200", CHART_SERIES_SMA200),
            ("ema20", CHART_SERIES_EMA20), ("bollinger", CHART_SERIES_BOLLINGER),
        )
        if overlays[key] is not None
    ]
    if show_bluetsman:
        legend_items += [
            (CHART_BL_SIGNAL, charts.OVERLAY_COLORS["bl_signal"], "tri-up accent"),
            (CHART_KAR_AL, t.WARN, "tri-down"),
            (CHART_SAT, t.DOWN, "tri-down"),
            (CHART_STOP, t.STOP, "tri-down"),
        ]
    legend_items += [
        (CHART_SERIES_MACD, charts.OVERLAY_COLORS["macd"], "line"),
        (CHART_SERIES_SIGNAL, charts.OVERLAY_COLORS["signal"], "line"),
    ]
    legend(legend_items)

    fig = charts.build_detail_figure(
        df=grafik[mask], overlays=overlays, rsi_series=rsi(g_close, 14)[mask], macd_df=macd(g_close)[mask],
        currency_label=currency_label, device=device, **markers,
    )
    charts.show_chart(fig, device, key="hd_chart")
    _render_explanations(currency_label)

    _render_risk(feed.with_history(df_tl, gecmis))

    _render_bluetsman(sonuc, vade, provisional)

    _render_teknik_ozet(close, sma50_series, sma200_series, rsi_series, macd_df)

    _render_sinyal_karnesi(ticker, start_date, end_date, device)
