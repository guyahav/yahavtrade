import os
from datetime import datetime
from zoneinfo import ZoneInfo
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st
import yfinance as yf

TRACKER_FILE = "weekly_tracker.csv"

st.set_page_config(
    page_title="סורק מניות במשחק | Nasdaq 100",
    page_icon="🔥",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.markdown("""
<style>
    html, body, [class*="css"], .stApp, .main .block-container {
        direction: rtl;
        text-align: right;
    }
    section[data-testid="stSidebar"] > div {
        direction: rtl;
        text-align: right;
    }
    div[data-testid="stMetric"] {
        text-align: right;
        background-color: rgba(128, 128, 128, 0.06);
        padding: 12px 16px;
        border-radius: 10px;
        border: 1px solid rgba(128, 128, 128, 0.15);
    }
    div[data-testid="stMetricValue"], div[data-testid="stMetricDelta"] {
        direction: ltr;
        text-align: right;
        justify-content: flex-end;
    }
    .stPlotlyChart, div[data-testid="stDataFrame"] {
        direction: ltr;
    }
    h1, h2, h3, h4, p, label, span {
        text-align: right;
    }
    div[data-testid="stTabs"] button {
        font-size: 1.02rem;
        font-weight: 600;
    }
</style>
""", unsafe_allow_html=True)

FALLBACK_TICKERS = [
    "AAPL", "MSFT", "NVDA", "AMZN", "META", "AVGO", "GOOGL", "GOOG", "TSLA", "COST",
    "NFLX", "TMUS", "ASML", "CSCO", "AZN", "LIN", "PEP", "ADBE", "TXN", "QCOM",
    "AMD", "ISRG", "INTU", "BKNG", "AMAT", "CMCSA", "AMGN", "HON", "PDD", "VRTX",
    "PANW", "ADP", "GILD", "MU", "LRCX", "ADI", "KLAC", "MELI", "CRWD", "SNPS",
    "CDNS", "REGN", "MDLZ", "ABNB", "CEG", "DASH", "FTNT", "MRVL", "PYPL", "PLTR"
]

def get_market_phase_and_vol_factor():
    """מחזיר: (פקטור RVOL, שם השלב, המלצת פעולה)."""
    try:
        ny_tz = ZoneInfo("America/New_York")
        now_ny = datetime.now(ny_tz)
    except Exception:
        return 1.0, "שוק (ללא אזור זמן)", "הרץ python -m pip install tzdata בטרמינל להתאמת שעות מדויקת."

    if now_ny.weekday() >= 5:
        return 1.0, "סוף שבוע – השוק סגור", "מציג נתוני יום המסחר האחרון. מעולה לבדיקת גרפים ו-Backtest."

    hm = now_ny.hour * 60 + now_ny.minute
    pre_start = 4 * 60          # 04:00 NY
    reg_open = 9 * 60 + 30      # 09:30 NY (16:30 IL)
    orb_end = 10 * 60           # 10:00 NY (17:00 IL)
    reg_close = 16 * 60         # 16:00 NY (23:00 IL)

    if pre_start <= hm < reg_open:
        return 1.0, "🟡 טרום-מסחר (Pre-Market)", "זמן הכנה: חפש מניות עם Gap Up ו-PMH ברור לקראת הפתיחה ב-16:30."
    elif reg_open <= hm < orb_end:
        elapsed = max(hm - reg_open, 10)
        factor = 390.0 / elapsed
        return factor, "🟢 חלון פתיחה (ORB – 30 דק' ראשונות)", f"זמן השיא לפריצות! RVOL מנורמל פי {factor:.2f}. חפש פריצה מעל PMH ו-PDH."
    elif orb_end <= hm < reg_close:
        elapsed = hm - reg_open
        factor = 390.0 / elapsed
        return factor, f"🟢 מסחר פעיל ({elapsed} דק' מפתיחה)", f"RVOL מנורמל פי {factor:.2f}. חפש המשך מגמה מעל VWAP ו-PDH."
    else:
        return 1.0, "⚪ מחוץ לשעות המסחר הפעילות", "מציג נתוני סגירה אחרונים. התכונן להרצה מחר בין 16:00 ל-17:00."

def load_tracker():
    cols = [
        "Date", "Timestamp", "Ticker", "Entry Price ($)", "SPY Entry ($)",
        "Hot Score", "RVOL (x)", "RS vs SPY %", "RSI (14)", "VWAP ($)"
    ]
    if os.path.exists(TRACKER_FILE):
        try:
            df = pd.read_csv(TRACKER_FILE)
            for c in cols:
                if c not in df.columns:
                    df[c] = None
            return df
        except Exception:
            pass
    return pd.DataFrame(columns=cols)

def save_pick(winner_row, spy_price):
    df = load_tracker()
    today_str = datetime.now().strftime("%Y-%m-%d")
    ticker = winner_row["Ticker"]

    if not df.empty and ((df["Date"] == today_str) & (df["Ticker"] == ticker)).any():
        return False, f"המניה {ticker} כבר נשמרה היום ({today_str}) בלוג המעקב."

    new_entry = pd.DataFrame([{
        "Date": today_str,
        "Timestamp": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "Ticker": ticker,
        "Entry Price ($)": float(winner_row["Price ($)"]),
        "SPY Entry ($)": float(spy_price) if spy_price else None,
        "Hot Score": float(winner_row["Hot Score"]),
        "RVOL (x)": float(winner_row["RVOL (x)"]),
        "RS vs SPY %": float(winner_row["RS vs SPY %"]),
        "RSI (14)": float(winner_row["RSI (14)"]),
        "VWAP ($)": float(winner_row["VWAP ($)"])
    }])

    df = pd.concat([df, new_entry], ignore_index=True)
    df.to_csv(TRACKER_FILE, index=False, encoding="utf-8-sig")
    return True, f"המניה {ticker} נשמרה בהצלחה למעקב השבועי במחיר ${winner_row['Price ($)']}!"

@st.cache_data(ttl=86400)
def get_nasdaq_100_tickers():
    try:
        tables = pd.read_html("https://en.wikipedia.org/wiki/Nasdaq-100")
        for table in tables:
            if "Ticker" in table.columns:
                return table["Ticker"].astype(str).str.replace(".", "-", regex=False).tolist()
            elif "Symbol" in table.columns:
                return table["Symbol"].astype(str).str.replace(".", "-", regex=False).tolist()
    except Exception:
        pass
    return FALLBACK_TICKERS

@st.cache_data(ttl=1800, show_spinner=False)
def get_ticker_alerts_and_news(ticker):
    earnings_str = "לא ידוע"
    is_earnings_soon = False
    news_items = []
    try:
        t = yf.Ticker(ticker)
        cal = t.calendar
        if isinstance(cal, dict) and "Earnings Date" in cal and cal["Earnings Date"]:
            edate = cal["Earnings Date"][0]
            if hasattr(edate, "strftime"):
                earnings_str = edate.strftime("%d/%m/%Y")
                days_away = (edate - datetime.now().date()).days
                if 0 <= days_away <= 7:
                    is_earnings_soon = True
                    earnings_str += f" (בעוד {days_away} ימים!)"
        raw_news = t.news or []
        for item in raw_news[:3]:
            content = item.get("content", item)
            title = content.get("title", "")
            link = ""
            if isinstance(content.get("canonicalUrl"), dict):
                link = content["canonicalUrl"].get("url", "")
            elif item.get("link"):
                link = item.get("link", "")
            if title:
                news_items.append({"title": title, "link": link})
    except Exception:
        pass
    return earnings_str, is_earnings_soon, news_items

def calculate_rsi(series, period=14):
    delta = series.diff()
    gain = delta.clip(lower=0).rolling(window=period).mean()
    loss = (-delta.clip(upper=0)).rolling(window=period).mean()
    rs = gain / loss.replace(0, float("nan"))
    return 100 - (100 / (1 + rs))

@st.cache_data(ttl=600, show_spinner=False)
def fetch_and_scan(tickers, vol_factor):
    all_symbols = list(set(tickers + ["SPY"]))

    daily_data = yf.download(
        all_symbols, period="3mo", interval="1d",
        auto_adjust=True, progress=False, group_by="ticker", threads=True
    )
    # משיכת נתונים תוך-יומיים כולל טרום-מסחר (prepost=True) לחישוב PMH ו-VWAP
    intraday_data = yf.download(
        all_symbols, period="1d", interval="5m", prepost=True,
        auto_adjust=True, progress=False, group_by="ticker", threads=True
    )

    spy_daily_return = 0.0
    spy_last_price = 0.0
    try:
        spy_df = daily_data["SPY"].dropna()
        if len(spy_df) >= 2:
            spy_last_price = float(spy_df["Close"].iloc[-1])
            spy_prev = float(spy_df["Close"].iloc[-2])
            spy_daily_return = ((spy_last_price - spy_prev) / spy_prev) * 100
    except Exception:
        pass

    results = []
    history_map = {}

    for ticker in tickers:
        try:
            df = daily_data[ticker].dropna()
            if len(df) < 25:
                continue

            close = df["Close"]
            high = df["High"]
            low = df["Low"]
            volume = df["Volume"]

            last_close = float(close.iloc[-1])
            prev_close = float(close.iloc[-2])
            last_open = float(df["Open"].iloc[-1])
            last_high = float(high.iloc[-1])
            last_low = float(low.iloc[-1])
            # רמת מפתח: הגבוה של יום המסחר הקודם (PDH)
            pdh = float(high.iloc[-2])
            above_pdh = last_close >= pdh

            daily_return = ((last_close - prev_close) / prev_close) * 100
            gap_pct = ((last_open - prev_close) / prev_close) * 100
            rs_vs_spy = daily_return - spy_daily_return

            day_range = last_high - last_low
            close_position = (last_close - last_low) / day_range if day_range > 0 else 0.5

            avg_vol_20 = float(volume.iloc[-21:-1].mean())
            last_vol = float(volume.iloc[-1])
            raw_rvol = last_vol / avg_vol_20 if avg_vol_20 > 0 else 0.0
            adj_rvol = raw_rvol * vol_factor

            sma_20 = float(close.rolling(20).mean().iloc[-1])
            rsi_14 = float(calculate_rsi(close, 14).iloc[-1])

            # חישוב VWAP ו-PMH (גבוה טרום-מסחר)
            vwap = last_close
            pmh = pdh
            above_vwap = True
            above_pmh = True
            try:
                idf = intraday_data[ticker].dropna()
                if not idf.empty and idf["Volume"].sum() > 0:
                    # המרת אינדקס לשעון ניו יורק כדי להפריד טרום-מסחר
                    idf_ny = idf.copy()
                    if idf_ny.index.tz is not None:
                        idf_ny.index = idf_ny.index.tz_convert("America/New_York")
                    pre_df = idf_ny.between_time("04:00", "09:29")
                    reg_df = idf_ny.between_time("09:30", "16:00")

                    if not pre_df.empty:
                        pmh = float(pre_df["High"].max())
                        above_pmh = last_close >= pmh

                    target_vwap_df = reg_df if not reg_df.empty else idf_ny
                    if target_vwap_df["Volume"].sum() > 0:
                        typical_price = (target_vwap_df["High"] + target_vwap_df["Low"] + target_vwap_df["Close"]) / 3
                        vwap = float((typical_price * target_vwap_df["Volume"]).sum() / target_vwap_df["Volume"].sum())
                        above_vwap = last_close >= vwap
            except Exception:
                pass

            # ציוני משנה מנורמלים (0 עד 1)
            norm_rvol = min(adj_rvol / 2.5, 1.0)
            norm_rs = min(max((rs_vs_spy + 0.5) / 3.5, 0.0), 1.0)
            norm_close_pos = min(max(close_position, 0.0), 1.0)
            norm_vwap = 1.0 if above_vwap else 0.0
            norm_breakout = (0.5 if above_pdh else 0.0) + (0.5 if above_pmh else 0.0)

            if 55 <= rsi_14 <= 70:
                norm_rsi = 1.0
            elif 45 <= rsi_14 < 55 or 70 < rsi_14 <= 78:
                norm_rsi = 0.6
            else:
                norm_rsi = 0.13

            results.append({
                "Ticker": ticker,
                "Price ($)": round(last_close, 2),
                "Daily %": round(daily_return, 2),
                "Gap %": round(gap_pct, 2),
                "RS vs SPY %": round(rs_vs_spy, 2),
                "RVOL (x)": round(adj_rvol, 2),
                "RSI (14)": round(rsi_14, 1),
                "VWAP ($)": round(vwap, 2),
                "PDH ($)": round(pdh, 2),
                "PMH ($)": round(pmh, 2),
                "Above PDH": above_pdh,
                "Above PMH": above_pmh,
                "Above VWAP": above_vwap,
                "Close Pos %": round(close_position * 100, 0),
                "Above SMA20": last_close > sma_20,
                "_norm_rvol": norm_rvol,
                "_norm_rs": norm_rs,
                "_norm_close_pos": norm_close_pos,
                "_norm_vwap": norm_vwap,
                "_norm_breakout": norm_breakout,
                "_norm_rsi": norm_rsi,
            })
            history_map[ticker] = df
        except Exception:
            continue

    return pd.DataFrame(results), history_map, round(spy_daily_return, 2), spy_last_price

@st.cache_data(ttl=600, show_spinner=False)
def get_live_prices(ticker_list):
    prices = {}
    unique_tickers = list(set(ticker_list + ["SPY"]))
    if not unique_tickers:
        return prices
    try:
        data = yf.download(unique_tickers, period="5d", interval="1d", auto_adjust=True, progress=False, group_by="ticker")
        for t in unique_tickers:
            try:
                tdf = data[t].dropna() if len(unique_tickers) > 1 else data.dropna()
                if not tdf.empty:
                    prices[t] = round(float(tdf["Close"].iloc[-1]), 2)
            except Exception:
                continue
    except Exception:
        pass
    return prices

@st.cache_data(ttl=3600, show_spinner=False)
import numpy as np

@st.cache_data(ttl=3600, show_spinner=False)
def run_weight_optimization(sample_tickers, n_trials=200):
    all_syms = list(set(sample_tickers + ["SPY"]))
    data = yf.download(all_syms, period="6mo", interval="1d", auto_adjust=True, progress=False, group_by="ticker")

    spy = data["SPY"].dropna()
    spy_ret = spy["Close"].pct_change() * 100

    stock_frames = {}
    for t in sample_tickers:
        try:
            df = data[t].dropna().copy()
            if len(df) < 40:
                continue
            df["ret"] = df["Close"].pct_change() * 100
            df["next_ret"] = df["ret"].shift(-1)
            df["rvol"] = df["Volume"] / df["Volume"].rolling(20).mean().shift(1)
            df["rs"] = df["ret"] - spy_ret
            rng = (df["High"] - df["Low"]).replace(0, float("nan"))
            df["close_pos"] = ((df["Close"] - df["Low"]) / rng).fillna(0.5)
            df["rsi"] = calculate_rsi(df["Close"], 14)
            df["above_sma"] = df["Close"] > df["Close"].rolling(20).mean()
            df["above_pdh"] = df["Close"] >= df["High"].shift(1)

            # נרמול (0 עד 1) — תואם לסורק היומי
            df["n_rvol"] = (df["rvol"] / 2.5).clip(0, 1)
            df["n_rs"] = ((df["rs"] + 0.5) / 3.5).clip(0, 1)
            df["n_bo"] = df["above_pdh"].astype(float)
            df["n_close"] = df["close_pos"].clip(0, 1)
            df["n_rsi"] = df["rsi"].apply(lambda x: 1.0 if 55 <= x <= 70 else (0.6 if 45 <= x <= 78 else 0.13))
            stock_frames[t] = df
        except Exception:
            continue

    valid_dates = spy.index[25:-2]
    rng_gen = np.random.default_rng(42)

    # יצירת שילובי משקולות (כולל ברירת מחדל + n_trials שילובים אקראיים שמסתכמים ל-100%)
    candidates = [
        {"rvol": 25, "rs": 20, "bo": 20, "cp": 15, "rsi": 20},
        {"rvol": 60, "rs": 15, "bo": 10, "cp": 10, "rsi": 5},
    ]
    for _ in range(n_trials):
        raw = rng_gen.dirichlet(np.ones(5)) * 100
        rounded = [int(round(x / 5) * 5) for x in raw]
        if sum(rounded) == 0:
            continue
        candidates.append({
            "rvol": rounded[0], "rs": rounded[1], "bo": rounded[2],
            "cp": rounded[3], "rsi": rounded[4]
        })

    # בניית מטריצות מהירות להאצת החישוב
    summary_rows = []
    for w in candidates:
        tot = sum(w.values())
        wr = w["rvol"] / tot
        wrs = w["rs"] / tot
        wbo = w["bo"] / tot
        wcp = w["cp"] / tot
        wrsi = w["rsi"] / tot

        daily_next_rets = []
        for d in valid_dates:
            best_score = -1
            best_next_ret = None
            for t, df in stock_frames.items():
                if d not in df.index:
                    continue
                row = df.loc[d]
                if not row["above_sma"] or pd.isna(row["next_ret"]):
                    continue
                score = (row["n_rvol"] * wr) + (row["n_rs"] * wrs) + (row["n_bo"] * wbo) + (row["n_close"] * wcp) + (row["n_rsi"] * wrsi)
                if score > best_score:
                    best_score = score
                    best_next_ret = float(row["next_ret"])
            if best_next_ret is not None:
                daily_next_rets.append(best_next_ret)

        if daily_next_rets:
            s = pd.Series(daily_next_rets)
            cum_ret = ((1 + s / 100).prod() - 1) * 100
            win_rate = (s > 0).mean() * 100
            summary_rows.append({
                "תשואה מצטברת %": round(cum_ret, 2),
                "Win Rate %": round(win_rate, 1),
                "תשואה יומית ממוצעת %": round(s.mean(), 3),
                "RVOL": int(round(wr * 100)),
                "RS": int(round(wrs * 100)),
                "פריצת PDH": int(round(wbo * 100)),
                "מיקום בנר": int(round(wcp * 100)),
                "RSI": int(round(wrsi * 100)),
            })

    res_df = pd.DataFrame(summary_rows).drop_duplicates(subset=["RVOL", "RS", "פריצת PDH", "מיקום בנר", "RSI"])
    return res_df.sort_values("תשואה מצטברת %", ascending=False).head(10).reset_index(drop=True)
    return pd.DataFrame(summary_rows).sort_values("תשואה מצטברת (6 חודשים) %", ascending=False).reset_index(drop=True)

# --- סרגל צד ---
st.sidebar.header("⚙️ הגדרות סורק וסינון")

def get_q(key, default, cast=int):
    try:
        val = st.query_params.get(key)
        if val is None:
            return default
        if cast is bool:
            return str(val).lower() in ("1", "true", "yes")
        return cast(val)
    except Exception:
        return default

only_above_vwap = st.sidebar.checkbox("רק מניות מעל VWAP (שליטת קונים)", value=get_q("f_vwap", True, bool))
only_above_pdh = st.sidebar.checkbox("רק פריצות מעל גבוה אתמול (PDH)", value=get_q("f_pdh", False, bool))
only_above_sma = st.sidebar.checkbox("רק מניות מעל ממוצע נע 20 (SMA20)", value=get_q("f_sma", True, bool))
min_close_pos = st.sidebar.slider("קרבה מינימלית לגבוה היומי (%)", 0, 95, get_q("min_cp", 55, int), 5)
min_daily = st.sidebar.slider("תשואה יומית מינימלית (%)", -5.0, 10.0, get_q("min_d", 0.2, float), 0.2)
min_rvol = st.sidebar.slider("נפח יחסי מינימלי (RVOL x)", 0.2, 5.0, get_q("min_rv", 1.0, float), 0.1)
rsi_low = get_q("rsi_lo", 45, int)
rsi_high = get_q("rsi_hi", 78, int)
rsi_range = st.sidebar.slider("טווח RSI (14)", 10, 95, (rsi_low, rsi_high))

st.sidebar.markdown("---")
with st.sidebar.expander("⚖️ משקולות נוסחת Hot Score", expanded=True):
    w_rvol = st.slider("נפח יחסי (RVOL)", 0, 100, get_q("w_rvol", 25, int), 5)
    w_rs = st.slider("חוזק יחסי מול SPY", 0, 100, get_q("w_rs", 20, int), 5)
    w_breakout = st.slider("פריצת PDH + PMH", 0, 100, get_q("w_bo", 20, int), 5)
    w_close = st.slider("מיקום בנר (Close Pos)", 0, 100, get_q("w_cp", 15, int), 5)
    w_vwap = st.slider("מיקום מעל VWAP", 0, 100, get_q("w_vwap", 10, int), 5)
    w_rsi = st.slider("RSI בריא (55-70)", 0, 100, get_q("w_rsi", 10, int), 5)
    total_w = w_rvol + w_rs + w_breakout + w_close + w_vwap + w_rsi

if st.sidebar.button("💾 שמור את כל המדדים והמשקולות בכתובת", use_container_width=True):
    st.query_params.update({
        "f_vwap": str(only_above_vwap).lower(),
        "f_pdh": str(only_above_pdh).lower(),
        "f_sma": str(only_above_sma).lower(),
        "min_cp": str(min_close_pos),
        "min_d": str(min_daily),
        "min_rv": str(min_rvol),
        "rsi_lo": str(rsi_range[0]),
        "rsi_hi": str(rsi_range[1]),
        "w_rvol": str(w_rvol),
        "w_rs": str(w_rs),
        "w_bo": str(w_breakout),
        "w_cp": str(w_close),
        "w_vwap": str(w_vwap),
        "w_rsi": str(w_rsi),
    })
    st.sidebar.success("נשמר בכתובת! שמור את הדף במועדפים (Ctrl+D).")

st.sidebar.markdown("---")
if st.sidebar.button("🔄 רענן נתונים מהשוק", use_container_width=True):
    st.cache_data.clear()
    st.rerun()

# --- חישוב שלב המסחר הנוכחי ---
vol_factor, phase_name, phase_tip = get_market_phase_and_vol_factor()

st.title("🔥 סורק מניות במשחק – Nasdaq 100")
st.info(f"**{phase_name}** | {phase_tip}")

tab_scanner, tab_tracker, tab_backtest = st.tabs([
    "🔥 סורק יומי (רמות מפתח)",
    "📈 מעקב שבועי (מול SPY)",
    "🧪 Backtest משקולות"
])

with tab_scanner:
    tickers = get_nasdaq_100_tickers()

    with st.spinner(f"סורק {len(tickers)} מניות ענק + רמות PDH, PMH, VWAP ו-SPY..."):
        raw_df, history_map, spy_ret, spy_price = fetch_and_scan(tickers, round(vol_factor, 3))

    if raw_df.empty:
        st.error("לא הצלחנו למשוך נתונים כרגע. נסה ללחוץ על 'רענן נתונים מהשוק' בעוד דקה.")
    else:
        df_scored = raw_df.copy()
        if total_w > 0:
            df_scored["Hot Score"] = (
                (df_scored["_norm_rvol"] * w_rvol) +
                (df_scored["_norm_rs"] * w_rs) +
                (df_scored["_norm_breakout"] * w_breakout) +
                (df_scored["_norm_close_pos"] * w_close) +
                (df_scored["_norm_vwap"] * w_vwap) +
                (df_scored["_norm_rsi"] * w_rsi)
            ) / total_w * 100
        else:
            df_scored["Hot Score"] = 0.0
        df_scored["Hot Score"] = df_scored["Hot Score"].round(1)

        filtered = df_scored.copy()
        if only_above_vwap:
            filtered = filtered[filtered["Above VWAP"] == True]
        if only_above_pdh:
            filtered = filtered[filtered["Above PDH"] == True]
        if only_above_sma:
            filtered = filtered[filtered["Above SMA20"] == True]
        filtered = filtered[
            (filtered["Close Pos %"] >= min_close_pos) &
            (filtered["Daily %"] >= min_daily) &
            (filtered["RVOL (x)"] >= min_rvol) &
            (filtered["RSI (14)"] >= rsi_range[0]) &
            (filtered["RSI (14)"] <= rsi_range[1])
        ].sort_values("Hot Score", ascending=False).reset_index(drop=True)

        st.caption(f"📊 מדד SPY: **${spy_price:.2f}** ({spy_ret:+.2f}%) | נמצאו **{len(filtered)}** מניות שעומדות בסינון")

        if filtered.empty:
            st.warning("אין מניות שעומדות כרגע בכל התנאים המחמירים. נסה להוריד מעט את רף ה-RVOL או לבטל את הסינון של PDH/VWAP.")
        else:
            winner = filtered.iloc[0]

            col_title, col_save = st.columns([2.2, 1])
            with col_title:
                st.subheader(f"🏆 המניה המובילה כרגע: **{winner['Ticker']}** (ציון: {winner['Hot Score']}/100)")
            with col_save:
                if st.button(f"💾 שמור את {winner['Ticker']} למעקב השבועי", type="primary", use_container_width=True):
                    success, msg = save_pick(winner, spy_price)
                    if success:
                        st.success(msg)
                    else:
                        st.warning(msg)

            c1, c2, c3, c4, c5, c6 = st.columns(6)
            c1.metric("מחיר אחרון", f"${winner['Price ($)']}", f"{winner['Daily %']:+.2f}%")
            c2.metric("Gap פתיחה", f"{winner['Gap %']:+.2f}%")
            c3.metric("גבוה אתמול (PDH)", f"${winner['PDH ($)']}", "פריצה ✅" if winner["Above PDH"] else "מתחת ⏳")
            c4.metric("גבוה טרום (PMH)", f"${winner['PMH ($)']}", "פריצה ✅" if winner["Above PMH"] else "מתחת ⏳")
            c5.metric("VWAP", f"${winner['VWAP ($)']}", "מעל ✅" if winner["Above VWAP"] else "מתחת 🔻")
            c6.metric("RVOL (מותאם)", f"{winner['RVOL (x)']}x", f"RS: {winner['RS vs SPY %']:+.2f}%")

            with st.expander(f"📰 קטליזטור: חדשות והתרעת דוחות עבור {winner['Ticker']}", expanded=True):
                e_date, e_soon, news_list = get_ticker_alerts_and_news(winner["Ticker"])
                if e_soon:
                    st.error(f"⚠️ **אזהרת תנודתיות:** דוח כספי קרוב ב-**{e_date}**")
                else:
                    st.caption(f"📅 דוח כספי הבא: **{e_date}**")
                if news_list:
                    for n in news_list:
                        if n["link"]:
                            st.markdown(f"- [{n['title']}]({n['link']})")
                        else:
                            st.markdown(f"- {n['title']}")
                else:
                    st.caption("לא נמצאו כותרות חדשות עדכניות.")

            st.markdown("---")

            col_table, col_chart = st.columns([1.05, 1.15])
            with col_table:
                st.markdown(f"**📋 דירוג המניות ({len(filtered)}):**")
                display_cols = [
                    "Ticker", "Hot Score", "Price ($)", "Daily %", "Gap %",
                    "RS vs SPY %", "RVOL (x)", "Above PDH", "Above PMH"
                ]
                st.dataframe(filtered[display_cols], use_container_width=True, height=360)

                export_df = filtered[display_cols].copy()
                export_df.insert(0, "Scan_Date", datetime.now().strftime("%Y-%m-%d %H:%M"))
                st.download_button(
                    label="📥 הורד את טבלת הדירוג ל-CSV",
                    data=export_df.to_csv(index=False).encode("utf-8-sig"),
                    file_name=f"hot_stocks_{datetime.now().strftime('%Y-%m-%d')}.csv",
                    mime="text/csv",
                    use_container_width=True
                )

            with col_chart:
                selected_ticker = st.selectbox("בחר מניה לצפייה בגרף (40 ימי מסחר):", filtered["Ticker"].tolist())
                hist = history_map[selected_ticker].tail(40).copy()
                hist["SMA20"] = history_map[selected_ticker]["Close"].rolling(20).mean().tail(40)
                sel_row = filtered[filtered["Ticker"] == selected_ticker].iloc[0]

                fig = make_subplots(
                    rows=2, cols=1, shared_xaxes=True,
                    vertical_spacing=0.05, row_heights=[0.72, 0.28]
                )
                fig.add_trace(go.Candlestick(
                    x=hist.index, open=hist["Open"], high=hist["High"],
                    low=hist["Low"], close=hist["Close"], name=selected_ticker
                ), row=1, col=1)
                fig.add_trace(go.Scatter(
                    x=hist.index, y=hist["SMA20"], line=dict(color="orange", width=2), name="SMA 20"
                ), row=1, col=1)
                # קו אופקי לגבוה של אתמול (PDH)
                fig.add_hline(
                    y=sel_row["PDH ($)"], line_dash="dash", line_color="#22c55e",
                    annotation_text="PDH", row=1, col=1
                )
                fig.add_trace(go.Bar(
                    x=hist.index, y=hist["Volume"], name="Volume", marker_color="rgba(100,150,255,0.5)"
                ), row=2, col=1)

                fig.update_layout(
                    height=450, xaxis_rangeslider_visible=False,
                    margin=dict(l=10, r=10, t=30, b=10),
                    legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
                )
                st.plotly_chart(fig, use_container_width=True)

with tab_tracker:
    st.subheader("📈 לוח מעקב שבועי – ביצועי הבחירות שלך מול SPY")
    tracker_df = load_tracker()

    if tracker_df.empty:
        st.info("עדיין לא שמרת מניות למעקב השבועי. עבור לטאב **'סורק יומי'** ולחץ על הכפתור **'שמור את המניה למעקב השבועי'**.")
    else:
        with st.spinner("מעדכן מחירים חיים עבור המניות במעקב ומדד SPY..."):
            live_prices = get_live_prices(tracker_df["Ticker"].tolist())

        spy_now = live_prices.get("SPY")
        tracker_df["Current Price ($)"] = tracker_df["Ticker"].map(live_prices)
        tracker_df["Live Return %"] = (
            (tracker_df["Current Price ($)"] - tracker_df["Entry Price ($)"]) / tracker_df["Entry Price ($)"] * 100
        ).round(2)

        if spy_now is not None and "SPY Entry ($)" in tracker_df.columns:
            tracker_df["SPY Entry ($)"] = pd.to_numeric(tracker_df["SPY Entry ($)"], errors="coerce")
            tracker_df["SPY Return %"] = ((spy_now - tracker_df["SPY Entry ($)"]) / tracker_df["SPY Entry ($)"] * 100).round(2)
            tracker_df["Alpha vs SPY %"] = (tracker_df["Live Return %"] - tracker_df["SPY Return %"]).round(2)
        else:
            tracker_df["SPY Return %"] = None
            tracker_df["Alpha vs SPY %"] = None

        valid_returns = tracker_df["Live Return %"].dropna()
        valid_alpha = tracker_df["Alpha vs SPY %"].dropna()
        total_picks = len(tracker_df)
        win_rate = (valid_returns > 0).mean() * 100 if not valid_returns.empty else 0.0
        avg_return = valid_returns.mean() if not valid_returns.empty else 0.0
        avg_alpha = valid_alpha.mean() if not valid_alpha.empty else 0.0

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("סה\"כ בחירות", f"{total_picks}")
        m2.metric("אחוז הצלחה (Win Rate)", f"{win_rate:.1f}%")
        m3.metric("תשואה ממוצעת", f"{avg_return:+.2f}%")
        m4.metric("Alpha ממוצעת מול SPY", f"{avg_alpha:+.2f}%")

        st.markdown("---")
        chart_df = tracker_df.dropna(subset=["Live Return %"]).copy()
        if not chart_df.empty:
            chart_df["Label"] = chart_df["Date"] + " | " + chart_df["Ticker"]
            bar_fig = go.Figure()
            bar_fig.add_trace(go.Bar(name="המניה שנבחרה (%)", x=chart_df["Label"], y=chart_df["Live Return %"], marker_color="#22c55e"))
            if chart_df["SPY Return %"].notna().any():
                bar_fig.add_trace(go.Bar(name="SPY מאותו יום (%)", x=chart_df["Label"], y=chart_df["SPY Return %"], marker_color="#64748b"))
            bar_fig.update_layout(title="השוואת תשואה: המניות שלך מול SPY (%)", barmode="group", height=340, margin=dict(l=10, r=10, t=40, b=10))
            st.plotly_chart(bar_fig, use_container_width=True)

        display_tracker_cols = [
            "Date", "Ticker", "Entry Price ($)", "Current Price ($)",
            "Live Return %", "SPY Return %", "Alpha vs SPY %",
            "Hot Score", "RVOL (x)", "RS vs SPY %", "RSI (14)"
        ]
        st.dataframe(tracker_df[display_tracker_cols], use_container_width=True)

        b1, b2, b3 = st.columns([1.2, 1, 1])
        with b1:
            st.download_button("📥 ייצא את יומן המעקב ל-CSV", tracker_df.to_csv(index=False).encode("utf-8-sig"), "weekly_tracker_report.csv", "text/csv", use_container_width=True)
        with b2:
            if st.button("↩️ מחק שורה אחרונה", use_container_width=True):
                save_cols = ["Date", "Timestamp", "Ticker", "Entry Price ($)", "SPY Entry ($)", "Hot Score", "RVOL (x)", "RS vs SPY %", "RSI (14)", "VWAP ($)"]
                tracker_df.iloc[:-1][save_cols].to_csv(TRACKER_FILE, index=False, encoding="utf-8-sig")
                st.rerun()
        with b3:
            if st.button("🗑️ אפס את המעקב", use_container_width=True):
                if os.path.exists(TRACKER_FILE):
                    os.remove(TRACKER_FILE)
                st.rerun()

with tab_backtest:
    st.subheader("🧪 אופטימיזציית משקולות אוטומטית (על נתוני 6 חודשים)")
    st.caption("בודק 200 שילובים שונים של משקולות על 30 המניות הנזילות במדד ומציג את 10 השילובים המנצחים (ללא VWAP/PMH כי הם נתונים תוך-יומיים).")

    if st.button("▶️ מצא את המשקולות המנצחות", type="primary"):
        with st.spinner("מריץ אופטימיזציה על 200 שילובי משקולות (כ-15 שניות)..."):
            bt_df = run_weight_optimization(FALLBACK_TICKERS[:30], n_trials=200)
            st.session_state["opt_df"] = bt_df

    if "opt_df" in st.session_state and not st.session_state["opt_df"].empty:
        bt_df = st.session_state["opt_df"]
        best = bt_df.iloc[0]

        st.success(
            f"🏆 **השילוב המנצח:** תשואה מצטברת **{best['תשואה מצטברת %']:+.2f}%** | "
            f"Win Rate: **{best['Win Rate %']}%** | "
            f"משקולות: RVOL={best['RVOL']}, RS={best['RS']}, PDH={best['פריצת PDH']}, נר={best['מיקום בנר']}, RSI={best['RSI']}"
        )

        # כפתור שמעדכן אוטומטית את ה-URL ואת הסליידרים בסרגל הצד!
        if st.button("⚡ החל את המשקולות המנצחות על הסורק ועל המועדפים", use_container_width=True):
            st.query_params.update({
                "w_rvol": str(int(best["RVOL"])),
                "w_rs": str(int(best["RS"])),
                "w_bo": str(int(best["פריצת PDH"])),
                "w_cp": str(int(best["מיקום בנר"])),
                "w_vwap": "0",
                "w_rsi": str(int(best["RSI"])),
            })
            st.rerun()

        st.dataframe(bt_df, use_container_width=True)
