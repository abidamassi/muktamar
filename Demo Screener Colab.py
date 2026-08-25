"""
============================================================
 DEMO SCREENER
 Binance USDT Spot, 30m
 Google Colab ready

 LOGIC (pullback within trend):
   LONG  = MA20 > MA50 > MA100
           ADX > 20
           StochRSI %K < 40
           Price > EMA100

   SHORT = MA20 < MA50 < MA100
           ADX > 20
           StochRSI %K > 60
           Price < EMA100

 TP / SL = 2x ATR(14, Wilder) dari harga terakhir closed bar

 Table columns:
   #, Symbol, Price, All MA, ADX, StochRSI, 2x ATR (TP), 2x ATR (SL)
============================================================
"""

import requests
import pandas as pd
import numpy as np
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

# ============================================================
# 1. CONFIG
# ============================================================
CONFIG = {
    "min_volume_usdt": 1_000_000,
    "interval": "30m",
    "klines_limit": 300,
    "min_bars": 200,

    # Moving average stack
    "ma_fast": 20,
    "ma_mid": 50,
    "ma_slow": 100,

    # EMA trend filter
    "ema_filter": 100,

    # ADX (trend strength)
    "adx_period": 14,
    "adx_threshold": 20,

    # Stochastic RSI (pullback timing)
    "srsi_rsi_period": 14,
    "srsi_stoch_period": 14,
    "srsi_k": 3,
    "srsi_long_max": 40,
    "srsi_short_min": 60,

    # ATR untuk TP/SL
    "atr_period": 14,
    "atr_mult": 2.0,

    # Pakai candle terakhir yang sudah closed (-2) untuk hindari look-ahead
    "use_closed_bar": True,

    # Tampilkan kolom ATR % (opsional, default off)
    "show_atr_col": False,

    # Technical
    "base_url": None,
    "max_workers": 6,
    "request_sleep": 0.05,
    "diagnostic": True,
}

CANDIDATE_ENDPOINTS = [
    "https://data-api.binance.vision",
    "https://api-gcp.binance.com",
    "https://api3.binance.com",
    "https://api1.binance.com",
    "https://api2.binance.com",
    "https://api.binance.com",
]

# Leveraged token suffix, di-anchor supaya tidak menangkap substring random
LEVERAGED_SUFFIX = r"(UP|DOWN|BULL|BEAR)$"

STABLES = ["USDC", "TUSD", "FDUSD", "DAI", "BUSD", "USDP", "USTC",
           "EUR", "AEUR", "GBP", "XUSD", "USD1"]


# ============================================================
# 2. AUTO-DETECT ENDPOINT
# ============================================================
def find_working_endpoint():
    print("Finding a reachable Binance endpoint...")
    for base in CANDIDATE_ENDPOINTS:
        try:
            r = requests.get(f"{base}/api/v3/ticker/24hr", timeout=12)
            data = r.json()
            if isinstance(data, list) and len(data) > 100:
                print(f"  [OK] {base}  ({len(data)} pairs)\n")
                return base
            print(f"  [skip] {base} -> {str(data)[:70]}")
        except Exception as e:
            print(f"  [fail] {base} -> {str(e)[:55]}")
    return None


# ============================================================
# 3. INDICATORS
# ============================================================
def smma(s, p):
    """Wilder smoothing. Dipakai untuk ATR dan ADX."""
    return s.ewm(alpha=1 / p, adjust=False).mean()


def sma(s, p):
    return s.rolling(p).mean()


def ema(s, p):
    return s.ewm(span=p, adjust=False).mean()


def true_range(df):
    high, low, close = df["high"], df["low"], df["close"]
    return pd.concat([high - low,
                      (high - close.shift()).abs(),
                      (low - close.shift()).abs()], axis=1).max(axis=1)


def atr(df, period):
    return smma(true_range(df), period)


def adx(df, period):
    high, low, close = df["high"], df["low"], df["close"]
    up = high.diff()
    down = -low.diff()
    plus_dm = np.where((up > down) & (up > 0), up, 0.0)
    minus_dm = np.where((down > up) & (down > 0), down, 0.0)
    atr_v = smma(true_range(df), period)
    pdi = 100 * smma(pd.Series(plus_dm, index=df.index), period) / atr_v
    mdi = 100 * smma(pd.Series(minus_dm, index=df.index), period) / atr_v
    dx = 100 * (pdi - mdi).abs() / (pdi + mdi).replace(0, np.nan)
    return smma(dx, period)


def stoch_rsi_k(s, cfg):
    d = s.diff()
    g = d.clip(lower=0).ewm(alpha=1 / cfg["srsi_rsi_period"], adjust=False).mean()
    l = (-d.clip(upper=0)).ewm(alpha=1 / cfg["srsi_rsi_period"], adjust=False).mean()
    rs = g / l.replace(0, np.nan)
    rsi = 100 - (100 / (1 + rs))
    p = cfg["srsi_stoch_period"]
    rmin, rmax = rsi.rolling(p).min(), rsi.rolling(p).max()
    st = 100 * (rsi - rmin) / (rmax - rmin).replace(0, np.nan)
    return st.rolling(cfg["srsi_k"]).mean()


# ============================================================
# 4. DATA
# ============================================================
def strip_quote(sym, quote="USDT"):
    """Buang suffix quote asset saja, bukan semua kemunculan string."""
    return sym[:-len(quote)] if sym.endswith(quote) else sym


def get_usdt_universe(cfg):
    data = requests.get(f"{cfg['base_url']}/api/v3/ticker/24hr", timeout=15).json()
    if not isinstance(data, list):
        raise RuntimeError(f"Not a list: {str(data)[:120]}")

    df = pd.DataFrame(data)
    df["quoteVolume"] = pd.to_numeric(df["quoteVolume"], errors="coerce")
    df = df[df["symbol"].str.endswith("USDT")].copy()
    df = df[df["quoteVolume"] > cfg["min_volume_usdt"]]

    df["base"] = df["symbol"].apply(strip_quote)
    df = df[~df["base"].str.contains(LEVERAGED_SUFFIX, regex=True, na=False)]
    df = df[~df["base"].isin(STABLES)]

    return df[["symbol", "quoteVolume"]].reset_index(drop=True)


def get_klines(symbol, cfg):
    params = {"symbol": symbol, "interval": cfg["interval"], "limit": cfg["klines_limit"]}
    try:
        data = requests.get(f"{cfg['base_url']}/api/v3/klines",
                            params=params, timeout=15).json()
        if not isinstance(data, list) or len(data) < cfg["min_bars"]:
            return None
        df = pd.DataFrame(data, columns=["time", "open", "high", "low", "close", "volume",
                                         "ct", "qv", "trades", "tb", "tq", "ig"])
        for c in ["open", "high", "low", "close", "volume"]:
            df[c] = pd.to_numeric(df[c])
        return df
    except Exception:
        return None


# ============================================================
# 5. EVALUATE
# ============================================================
def evaluate(symbol, cfg):
    df = get_klines(symbol, cfg)
    time.sleep(cfg["request_sleep"])
    if df is None:
        return None

    i = -2 if cfg["use_closed_bar"] else -1
    close = df["close"]

    price = close.iloc[i]
    ma_f = sma(close, cfg["ma_fast"]).iloc[i]
    ma_m = sma(close, cfg["ma_mid"]).iloc[i]
    ma_s = sma(close, cfg["ma_slow"]).iloc[i]
    ema_v = ema(close, cfg["ema_filter"]).iloc[i]
    adx_v = adx(df, cfg["adx_period"]).iloc[i]
    srsi_v = stoch_rsi_k(close, cfg).iloc[i]
    atr_v = atr(df, cfg["atr_period"]).iloc[i]

    vals = [price, ma_f, ma_m, ma_s, ema_v, adx_v, srsi_v, atr_v]
    if any(pd.isna(v) for v in vals):
        return None
    if price <= 0 or atr_v <= 0:
        return None

    dist = cfg["atr_mult"] * atr_v

    ma_up = ma_f > ma_m > ma_s
    ma_down = ma_f < ma_m < ma_s
    adx_ok = adx_v > cfg["adx_threshold"]
    ema_up = price > ema_v
    ema_down = price < ema_v
    srsi_long = srsi_v < cfg["srsi_long_max"]
    srsi_short = srsi_v > cfg["srsi_short_min"]

    long_ok = ma_up and adx_ok and srsi_long and ema_up
    short_ok = ma_down and adx_ok and srsi_short and ema_down

    return {
        "symbol": symbol,
        "price": price,
        "all_ma": "Yes" if (ma_up or ma_down) else "No",
        "adx": round(adx_v, 1),
        "stochRSI": round(srsi_v, 1),
        "atr": atr_v,
        "atr_pct": round((atr_v / price) * 100, 2),

        "tp_long": price + dist,
        "sl_long": price - dist,
        "tp_short": price - dist,
        "sl_short": price + dist,

        "_ma_up": ma_up, "_ma_down": ma_down,
        "_adx_ok": adx_ok,
        "_ema_up": ema_up, "_ema_down": ema_down,
        "_srsi_long": srsi_long, "_srsi_short": srsi_short,
        "_long_ok": long_ok, "_short_ok": short_ok,
    }


# ============================================================
# 6. TABLE
# ============================================================
DISPLAY_NAMES = {
    "symbol": "SYMBOL",
    "price": "PRICE",
    "all_ma": "ALL MA",
    "adx": "ADX",
    "stochRSI": "STOCHRSI",
    "atr_pct": "ATR %",
    "tp": "2x ATR (TP)",
    "sl": "2x ATR (SL)",
}


def render_table(df):
    if df.empty:
        return None
    df = df.rename(columns=DISPLAY_NAMES).copy()
    df.insert(0, "#", range(1, len(df) + 1))

    fmt = {
        "PRICE": "{:.6g}",
        "ADX": "{:.1f}",
        "STOCHRSI": "{:.1f}",
        "2x ATR (TP)": "{:.6g}",
        "2x ATR (SL)": "{:.6g}",
    }
    if "ATR %" in df.columns:
        fmt["ATR %"] = "{:.2f}%"

    return (
        df.style.hide(axis="index")
        .set_table_styles([
            {"selector": "th", "props": [
                ("border-bottom", "2px solid #333"), ("color", "#000"),
                ("font-family", "monospace"), ("font-size", "13px"),
                ("font-weight", "700"), ("text-align", "left"),
                ("padding", "6px 14px")]},
            {"selector": "td", "props": [
                ("font-family", "monospace"), ("font-size", "13px"),
                ("padding", "5px 14px"), ("border-bottom", "1px solid #ddd"),
                ("color", "#000")]},
            {"selector": "table", "props": [
                ("border-collapse", "collapse"), ("margin", "4px 0 20px 0")]},
        ])
        .format(fmt)
    )


def show(styler, title, count):
    from IPython.display import display, HTML
    header = (f'<div style="font-family:monospace;margin:12px 0 2px 0;">'
              f'<span style="font-size:14px;font-weight:700;color:#000;">{title}</span>'
              f'<span style="font-size:12px;color:#666;margin-left:8px;">'
              f'({count})</span></div>')
    display(HTML(header))
    if styler is not None:
        display(styler)
    else:
        display(HTML('<div style="font-family:monospace;color:#999;'
                     'font-size:12px;padding:4px 0 16px;">none</div>'))


def show_disclaimer():
    try:
        from IPython.display import display, HTML
        display(HTML(
            '<div style="font-family:monospace;font-size:12px;color:#000;'
            'border-top:1px solid #333;margin-top:14px;padding-top:8px;'
            'font-weight:700;">Disclaimer On</div>'
        ))
    except Exception:
        print("\n" + "-" * 60)
        print("Disclaimer On")


# ============================================================
# 7. RUNNER
# ============================================================
def build_out_cols(cfg):
    cols = ["symbol", "price", "all_ma", "adx", "stochRSI"]
    if cfg["show_atr_col"]:
        cols.append("atr_pct")
    cols += ["tp", "sl"]
    return cols


def run_screener(cfg=CONFIG):
    print("=" * 60)
    print(f" DEMO SCREENER | {cfg['interval']} | "
          f"MA{cfg['ma_fast']}>{cfg['ma_mid']}>{cfg['ma_slow']} + "
          f"ADX>{cfg['adx_threshold']} + StochRSI + EMA{cfg['ema_filter']}")
    print(f" TP/SL = {cfg['atr_mult']}x ATR({cfg['atr_period']})")
    print("=" * 60 + "\n")

    base = find_working_endpoint()
    if base is None:
        print("All endpoints failed. Runtime -> Restart runtime, then rerun.")
        return pd.DataFrame()
    cfg["base_url"] = base

    universe = get_usdt_universe(cfg)
    print(f"Liquid universe (vol > ${cfg['min_volume_usdt']:,.0f}): {len(universe)} coins\n")

    rows = []
    symbols = universe["symbol"].tolist()
    with ThreadPoolExecutor(max_workers=cfg["max_workers"]) as ex:
        futs = {ex.submit(evaluate, s, cfg): s for s in symbols}
        done = 0
        for f in as_completed(futs):
            done += 1
            if done % 50 == 0:
                print(f"  ...processed {done}/{len(symbols)}")
            r = f.result()
            if r:
                rows.append(r)

    if not rows:
        print("\nNo valid data.")
        return pd.DataFrame()

    res = pd.DataFrame(rows)

    if cfg["diagnostic"]:
        n = len(res)
        # Incremental value of EMA filter di atas MA stack
        long_ma_only = res["_ma_up"] & res["_adx_ok"] & res["_srsi_long"]
        long_ema_cut = (long_ma_only & ~res["_ema_up"]).sum()
        short_ma_only = res["_ma_down"] & res["_adx_ok"] & res["_srsi_short"]
        short_ema_cut = (short_ma_only & ~res["_ema_down"]).sum()

        print("\n" + "-" * 60)
        print(f" DIAGNOSTIC (out of {n} coins):")
        print(f"   MA stack UP           : {res['_ma_up'].sum()}")
        print(f"   MA stack DOWN         : {res['_ma_down'].sum()}")
        print(f"   ADX > {cfg['adx_threshold']}             : {res['_adx_ok'].sum()}")
        print(f"   Price > EMA{cfg['ema_filter']}        : {res['_ema_up'].sum()}")
        print(f"   PASS ALL (LONG)       : {res['_long_ok'].sum()}")
        print(f"   PASS ALL (SHORT)      : {res['_short_ok'].sum()}")
        print(f"   Median ATR %          : {res['atr_pct'].median():.2f}%")
        print("   --- incremental filter check ---")
        print(f"   LONG  dibuang oleh EMA{cfg['ema_filter']} saja : {long_ema_cut}"
              f" dari {int(long_ma_only.sum())}")
        print(f"   SHORT dibuang oleh EMA{cfg['ema_filter']} saja : {short_ema_cut}"
              f" dari {int(short_ma_only.sum())}")
        print("-" * 60)

    out_cols = build_out_cols(cfg)

    longs = (res[res["_long_ok"]]
             .sort_values("adx", ascending=False)
             .rename(columns={"tp_long": "tp", "sl_long": "sl"})
             .reindex(columns=out_cols)
             .reset_index(drop=True))

    shorts = (res[res["_short_ok"]]
              .sort_values("adx", ascending=False)
              .rename(columns={"tp_short": "tp", "sl_short": "sl"})
              .reindex(columns=out_cols)
              .reset_index(drop=True))

    try:
        show(render_table(longs), "LONG CANDIDATES", len(longs))
        show(render_table(shorts), "SHORT CANDIDATES", len(shorts))
        show_disclaimer()
    except Exception:
        print("\nLONG:\n", longs.to_string() if len(longs) else " (empty)")
        print("\nSHORT:\n", shorts.to_string() if len(shorts) else " (empty)")
        print("\n" + "-" * 60)
        print("Disclaimer On")

    out = pd.concat([longs.assign(side="LONG"), shorts.assign(side="SHORT")],
                    ignore_index=True)
    if len(out):
        out.to_csv("demo_screener_results.csv", index=False)
        print("[saved] demo_screener_results.csv")

    return res


if __name__ == "__main__":
    result = run_screener(CONFIG)