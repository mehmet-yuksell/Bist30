"""Bluetsman v2 — "Bluetsman-Alım" ve "Bluetsman-Sat" Pine göstergelerinin Python karşılığı.

Kaynak: pine/bluetsman-alim-v2.pine ve pine/bluetsman-sat-v2.pine (varsayılan ayarlarla). İki
göstergenin ortak durum makinesi tek hesapta yürütülür; sonuç iki script'in grafikte gösterdiğiyle
aynıdır (alımda "pozisyon kapanmadan yeni alım gösterme", satışta "alım olmadan satış gösterme" açık).

- Alım: EMA 13, EMA 34'ü yukarı kestiği mumda alım skoru en az 50 ise sinyal (70+ güçlü).
- Satış: EMA 5, EMA 13'ü aşağı kestiği mumda satış skoru 50-69 ise KAR AL, 70+ ise SAT.
- STOP: kapanış, alış kapanışı − 2 × alış mumundaki ATR(14) altına inerse.
- KAR AL "kısmi sat" modundadır: pozisyonu kapatmaz, pozisyon başına bir kez çıkar.
- Skorlar yedi bileşenin 0-1 oranlarının ağırlıklı ortalamasıdır (0-100); MACD ve momentum ATR'ye
  bölünür, böylece ucuz ve pahalı hissede aynı ölçektedir.

Pine'daki karşılıklar:
- ta.ema -> indicators.ema, ta.rsi -> indicators.rsi (Wilder), ta.macd -> indicators.macd
- ta.rma -> rma(), ta.tr / ta.atr -> true_range() / atr()
- ta.supertrend -> supertrend(), ta.dmi -> dmi() (TradingView'in referans uygulamaları)
- Pine'da `na` içeren karşılaştırmalar `false` döner; pandas'ta NaN karşılaştırmaları da False'tur.

Pine'dan tek fark: repaint koruması (sinyal yalnız kapanmış mumda) burada yoktur; tüm mumlar
kapanmış sayılır. Seans sürerken son mum panelde "ön sinyal" olarak işaretlenir.

Yalnızca bir koşul taramasıdır; yatırım tavsiyesi değildir.
"""

import math

import numpy as np
import pandas as pd

from indicators import ema, macd, rsi

# Alım
EMA_FAST = 13
EMA_SLOW = 34
SUPERTREND_FACTOR = 3.0
SUPERTREND_ATR = 10

# Satış
SELL_EMA_FAST = 5
SELL_EMA_SLOW = 13
SELL_SUPERTREND_FACTOR = 2.5

# Ortak göstergeler
DI_LENGTH = 14
ADX_SMOOTHING = 14
ADX_THRESHOLD = 20.0
RSI_LENGTH = 14
RSI_FULL = 65.0           # alımda RSI 50 → 0, bu seviye → tam puan
RSI_OVERBOUGHT = 75.0     # alımda bunun üstünde RSI puanı yarıya iner
RSI_TOP = 70.0            # satışta RSI bu seviyenin üstünden dönerse tam puan
RSI_TURN_WINDOW = 5
MACD_FULL = 0.25          # histogram / ATR
MOMENTUM_BARS = 5
MOMENTUM_FULL = 1.5       # ATR katı
VOLUME_LENGTH = 20
VOLUME_FULL = 2.0         # hacim / ortalama: 1,0 → 0, bu kat → tam puan
ATR_LENGTH = 14           # normalleştirme ve stop için

MIN_SCORE = 50
STRONG_SCORE = 70
STOP_MULTIPLIER = 2.0
KAR_AL_PARTIAL = True     # "Kısmi sat": KAR AL pozisyonu kapatmaz

COMPONENTS = ("trend", "adx", "rsi", "macd", "volume", "momentum", "price")
MAX_POINTS = dict(zip(COMPONENTS, (20, 15, 15, 15, 15, 10, 10)))    # alım ağırlıkları (toplam 100)
SELL_POINTS = dict(zip(COMPONENTS, (15, 15, 15, 15, 15, 15, 10)))   # satış ağırlıkları (toplam 100)
SELL_PREFIX = "s_"


def scale(value: pd.Series, low: float, high: float) -> pd.Series:
    """Pine'daki olcekle: low → 0, high → 1, arası doğrusal; NaN → 0."""
    if high <= low:
        return pd.Series(0.0, index=value.index)
    return ((value - low) / (high - low)).clip(lower=0.0, upper=1.0).fillna(0.0)


def rma(series: pd.Series, length: int) -> pd.Series:
    """Pine ta.rma: ilk `length` değerin basit ortalamasıyla başlar, sonra Wilder düzeltmesi."""
    # Döngü numpy skalerleri yerine düz Python listeleri üzerinde döner: tarama 100 hisse için
    # bunu birkaç kez çalıştırır ve skaler indeksleme belirgin şekilde yavaştır.
    values = series.to_numpy(dtype=float).tolist()
    seed = series.rolling(length).mean().to_numpy().tolist()
    out = [math.nan] * len(values)
    alpha = 1.0 / length
    prev = math.nan
    for i, value in enumerate(values):
        prev = seed[i] if math.isnan(prev) else alpha * value + (1 - alpha) * prev
        out[i] = prev
    return pd.Series(out, index=series.index, dtype=float)


def true_range(df: pd.DataFrame, handle_na: bool = False) -> pd.Series:
    """Pine ta.tr(handle_na): önceki kapanış yoksa NaN (False) ya da yüksek-düşük (True)."""
    prev_close = df["Close"].shift(1)
    tr = pd.concat(
        [df["High"] - df["Low"], (df["High"] - prev_close).abs(), (df["Low"] - prev_close).abs()],
        axis=1,
    ).max(axis=1, skipna=False)
    if handle_na:
        tr = tr.where(prev_close.notna(), df["High"] - df["Low"])
    return tr


def atr(df: pd.DataFrame, length: int) -> pd.Series:
    """Pine ta.atr: ta.rma(ta.tr(true), length)."""
    return rma(true_range(df, handle_na=True), length)


def dmi(df: pd.DataFrame, di_length: int = DI_LENGTH, adx_smoothing: int = ADX_SMOOTHING):
    """Pine ta.dmi: (+DI, −DI, ADX)."""
    up = df["High"].diff()
    down = -df["Low"].diff()
    plus_dm = pd.Series(np.where((up > down) & (up > 0), up, 0.0), index=df.index).where(up.notna())
    minus_dm = pd.Series(np.where((down > up) & (down > 0), down, 0.0), index=df.index).where(down.notna())
    trur = rma(true_range(df), di_length)
    plus = (100 * rma(plus_dm, di_length) / trur).ffill()     # fixnan
    minus = (100 * rma(minus_dm, di_length) / trur).ffill()
    total = plus + minus
    adx_value = 100 * rma((plus - minus).abs() / total.where(total != 0, 1.0), adx_smoothing)
    return plus, minus, adx_value


def supertrend(df: pd.DataFrame, factor: float, atr_period: int):
    """Pine ta.supertrend: (çizgi, yön); yön −1 yükseliş, +1 düşüş."""
    atr_values = atr(df, atr_period).to_numpy(dtype=float).tolist()
    close = df["Close"].to_numpy(dtype=float).tolist()
    hl2 = ((df["High"] + df["Low"]) / 2).to_numpy(dtype=float).tolist()
    n = len(close)
    line = [math.nan] * n
    direction = [math.nan] * n
    lower_prev = upper_prev = 0.0      # nz(band[1])
    for i in range(n):
        lower = hl2[i] - factor * atr_values[i]
        upper = hl2[i] + factor * atr_values[i]
        prev_close = close[i - 1] if i else math.nan
        if not (lower > lower_prev or prev_close < lower_prev):
            lower = lower_prev
        if not (upper < upper_prev or prev_close > upper_prev):
            upper = upper_prev
        if i == 0 or math.isnan(atr_values[i - 1]):
            d = 1
        elif line[i - 1] == upper_prev:
            d = -1 if close[i] > upper else 1
        else:
            d = 1 if close[i] < lower else -1
        direction[i] = d
        line[i] = lower if d == -1 else upper
        lower_prev = 0.0 if math.isnan(lower) else lower
        upper_prev = 0.0 if math.isnan(upper) else upper
    return pd.Series(line, index=df.index, dtype=float), pd.Series(direction, index=df.index, dtype=float)


def crossover(a: pd.Series, b: pd.Series) -> pd.Series:
    return (a > b) & (a.shift(1) <= b.shift(1))


def crossunder(a: pd.Series, b: pd.Series) -> pd.Series:
    return (a < b) & (a.shift(1) >= b.shift(1))


def bars_since(condition: pd.Series) -> pd.Series:
    """Pine ta.barssince: koşulun en son doğru olduğu bardan bu yana bar sayısı; hiç olmadıysa NaN."""
    positions = np.arange(len(condition))
    last = np.maximum.accumulate(np.where(condition.to_numpy(dtype=bool), positions, -1))
    return pd.Series(np.where(last >= 0, positions - last, np.nan), index=condition.index)


def _weighted(fractions: dict[str, pd.Series], weights: dict[str, int]) -> pd.Series:
    total = sum(weights.values())
    points = sum(weights[c] * fractions[c] for c in COMPONENTS)
    return points / total * 100 if total > 0 else points * 0.0


def compute(df: pd.DataFrame) -> pd.DataFrame:
    """OHLCV verisinden her bar için alım ve satış skorları, sinyaller ve pozisyon durumu.

    Döner sütunlar:
    - alım: ema_fast, ema_slow, ema_cross (tetik), trend_up, f_<bileşen> (0-1), p_<bileşen> (puan),
      score, buy_raw (tetik + skor ≥ 50), buy_signal (grafikte görünen: pozisyon boştayken)
    - satış (s_ önekli): s_ema_fast, s_ema_slow, s_ema_cross, s_trend_down, s_f_*, s_p_*, s_sell_score,
      s_sell_raw, s_sat, s_kar_al, s_stop, s_sell_signal (sat, kar_al ya da stop)
    - pozisyon: pozisyonda, alis_fiyati, stop_seviyesi, kar_zarar (%), cikis_kar_zarar (% , çıkış barında)
    - açıklama: rsi_value, adx_value, plus_di, minus_di, macd_hist, macd_atr, momentum_atr, volume_ratio, atr
    """
    close, open_ = df["Close"], df["Open"]
    volume = df["Volume"].astype(float).fillna(0.0)

    ema_fast, ema_slow = ema(close, EMA_FAST), ema(close, EMA_SLOW)
    s_ema_fast, s_ema_slow = ema(close, SELL_EMA_FAST), ema(close, SELL_EMA_SLOW)
    _, buy_dir = supertrend(df, SUPERTREND_FACTOR, SUPERTREND_ATR)
    _, sell_dir = supertrend(df, SELL_SUPERTREND_FACTOR, SUPERTREND_ATR)
    plus, minus, adx_value = dmi(df)
    rsi_value = rsi(close, RSI_LENGTH)
    hist = macd(close)["histogram"]
    atr_value = atr(df, ATR_LENGTH)
    macd_atr = (hist / atr_value).where(atr_value > 0, 0.0)
    momentum_atr = ((close - close.shift(MOMENTUM_BARS)) / atr_value).where(atr_value > 0, 0.0)
    volume_sma = volume.rolling(VOLUME_LENGTH).mean()
    volume_ratio = (volume / volume_sma).where(volume_sma > 0, 0.0)

    trend_up = buy_dir < 0
    trend_down = sell_dir > 0
    adx_on = adx_value > ADX_THRESHOLD
    adx_strength = 0.5 + 0.5 * scale(adx_value, ADX_THRESHOLD, ADX_THRESHOLD + 20)

    buy_f = {
        "trend": trend_up.astype(float),
        "adx": adx_strength.where(adx_on & (plus > minus), 0.0),
        "rsi": scale(rsi_value, 50, RSI_FULL).where(~(rsi_value >= RSI_OVERBOUGHT), 0.5),
        "macd": scale(macd_atr, 0, MACD_FULL),
        "volume": scale(volume_ratio, 1.0, VOLUME_FULL),
        "momentum": scale(momentum_atr, 0, MOMENTUM_FULL),
        "price": (close > ema_slow).astype(float),
    }
    rsi_turn = bars_since(crossunder(rsi_value, pd.Series(RSI_TOP, index=df.index))).fillna(1000) <= RSI_TURN_WINDOW
    sell_f = {
        "trend": trend_down.astype(float),
        "adx": adx_strength.where(adx_on & (minus > plus), pd.Series(np.where(adx_on & (plus < plus.shift(1)), 0.4, 0.0), index=df.index)),
        "rsi": np.maximum(scale(50 - rsi_value, 0, 10), rsi_turn.astype(float)),
        "macd": np.maximum(scale(-macd_atr, 0, MACD_FULL), pd.Series(np.where(hist < hist.shift(1), 0.4, 0.0), index=df.index)),
        "volume": scale(volume_ratio, 1.0, VOLUME_FULL).where(close < open_, 0.0),
        "momentum": scale(-momentum_atr, 0, MOMENTUM_FULL),
        "price": (close < s_ema_slow).astype(float),
    }
    score = _weighted(buy_f, MAX_POINTS)
    sell_score = _weighted(sell_f, SELL_POINTS)

    buy_cross = crossover(ema_fast, ema_slow)
    sell_cross = crossunder(s_ema_fast, s_ema_slow)
    buy_raw = buy_cross & (score >= MIN_SCORE)
    sell_raw = sell_cross & (sell_score >= MIN_SCORE)

    pozisyon = _position_machine(close, buy_raw, sell_raw, sell_score, atr_value)

    out = pd.DataFrame(index=df.index)
    out["ema_fast"], out["ema_slow"], out["ema_cross"], out["trend_up"] = ema_fast, ema_slow, buy_cross, trend_up
    for c in COMPONENTS:
        out[f"f_{c}"] = buy_f[c]
        out[f"p_{c}"] = buy_f[c] * MAX_POINTS[c]
    out["score"] = score
    out["buy_raw"] = buy_raw
    out["buy_signal"] = pozisyon["yeni_alim"]

    p = SELL_PREFIX
    out[p + "ema_fast"], out[p + "ema_slow"], out[p + "ema_cross"] = s_ema_fast, s_ema_slow, sell_cross
    out[p + "trend_down"] = trend_down
    for c in COMPONENTS:
        out[f"{p}f_{c}"] = sell_f[c]
        out[f"{p}p_{c}"] = sell_f[c] * SELL_POINTS[c]
    out[p + "sell_score"] = sell_score
    out[p + "sell_raw"] = sell_raw
    out[p + "sat"] = pozisyon["yeni_sat"]
    out[p + "kar_al"] = pozisyon["yeni_kar_al"]
    out[p + "stop"] = pozisyon["yeni_stop"]
    out[p + "sell_signal"] = out[p + "sat"] | out[p + "kar_al"] | out[p + "stop"]

    for col in ("pozisyonda", "alis_fiyati", "stop_seviyesi", "kar_zarar", "cikis_kar_zarar"):
        out[col] = pozisyon[col]

    out["rsi_value"] = rsi_value
    out["adx_value"] = adx_value
    out["plus_di"] = plus
    out["minus_di"] = minus
    out["macd_hist"] = hist
    out["macd_atr"] = macd_atr
    out["momentum_atr"] = momentum_atr
    out["volume_ratio"] = volume / volume_sma
    out["atr"] = atr_value
    return out


def _position_machine(close: pd.Series, buy_raw: pd.Series, sell_raw: pd.Series,
                      sell_score: pd.Series, atr_value: pd.Series) -> pd.DataFrame:
    """İki Pine script'indeki ortak pozisyon durum makinesi (bar bar)."""
    closes = close.to_numpy(dtype=float).tolist()
    buys = buy_raw.to_numpy(dtype=bool).tolist()
    sells = sell_raw.to_numpy(dtype=bool).tolist()
    scores = sell_score.to_numpy(dtype=float).tolist()
    atrs = atr_value.to_numpy(dtype=float).tolist()
    n = len(closes)
    cols = {k: [False] * n for k in ("yeni_alim", "yeni_sat", "yeni_kar_al", "yeni_stop", "pozisyonda")}
    for k in ("alis_fiyati", "stop_seviyesi", "kar_zarar", "cikis_kar_zarar"):
        cols[k] = [math.nan] * n

    in_position, entry, entry_atr, kar_al_done = False, math.nan, math.nan, False
    for i in range(n):
        c = closes[i]
        if in_position:
            stop = entry - STOP_MULTIPLIER * entry_atr
            exit_now = False
            if c < stop:   # NaN stop → False (Pine ile aynı)
                cols["yeni_stop"][i] = exit_now = True
            elif sells[i]:
                if scores[i] >= STRONG_SCORE:
                    cols["yeni_sat"][i] = exit_now = True
                elif not KAR_AL_PARTIAL:
                    cols["yeni_kar_al"][i] = exit_now = True
                elif not kar_al_done:
                    cols["yeni_kar_al"][i] = kar_al_done = True
            if exit_now:
                cols["cikis_kar_zarar"][i] = (c - entry) / entry * 100
                in_position, entry, entry_atr, kar_al_done = False, math.nan, math.nan, False
        if buys[i] and not in_position:
            cols["yeni_alim"][i] = True
            in_position, entry, entry_atr, kar_al_done = True, c, atrs[i], False
        cols["pozisyonda"][i] = in_position
        if in_position:
            cols["alis_fiyati"][i] = entry
            cols["stop_seviyesi"][i] = entry - STOP_MULTIPLIER * entry_atr
            cols["kar_zarar"][i] = (c - entry) / entry * 100
    return pd.DataFrame(cols, index=close.index)
