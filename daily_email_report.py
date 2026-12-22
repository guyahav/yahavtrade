import os
import smtplib
from datetime import datetime
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
import pandas as pd
import yfinance as yf

# --- הגדרות מייל (מומלץ להגדיר כמשתני סביבה ב-GitHub Secrets) ---
SENDER_EMAIL = os.environ.get("SENDER_EMAIL", "YOUR_EMAIL@gmail.com")
APP_PASSWORD = os.environ.get("APP_PASSWORD", "YOUR_16_CHAR_APP_PASSWORD")
RECEIVER_EMAIL = os.environ.get("RECEIVER_EMAIL", "YOUR_EMAIL@gmail.com")

TICKERS = [
    "AAPL", "MSFT", "NVDA", "AMZN", "META", "AVGO", "GOOGL", "GOOG", "TSLA", "COST",
    "NFLX", "TMUS", "ASML", "CSCO", "AZN", "LIN", "PEP", "ADBE", "TXN", "QCOM",
    "AMD", "ISRG", "INTU", "BKNG", "AMAT", "CMCSA", "AMGN", "HON", "PDD", "VRTX",
    "PANW", "ADP", "GILD", "MU", "LRCX", "ADI", "KLAC", "MELI", "CRWD", "SNPS",
    "CDNS", "REGN", "MDLZ", "ABNB", "CEG", "DASH", "FTNT", "MRVL", "PYPL", "PLTR"
]

def calculate_rsi(series, period=14):
    delta = series.diff()
    gain = delta.clip(lower=0).rolling(window=period).mean()
    loss = (-delta.clip(upper=0)).rolling(window=period).mean()
    rs = gain / loss.replace(0, float("nan"))
    return 100 - (100 / (1 + rs))

def scan_top_stocks():
    all_symbols = list(set(TICKERS + ["SPY"]))
    data = yf.download(all_symbols, period="3mo", interval="1d", auto_adjust=True, progress=False, group_by="ticker", threads=True)

    spy_df = data["SPY"].dropna()
    spy_ret = ((float(spy_df["Close"].iloc[-1]) - float(spy_df["Close"].iloc[-2])) / float(spy_df["Close"].iloc[-2])) * 100

    rows = []
    for t in TICKERS:
        try:
            df = data[t].dropna()
            if len(df) < 25:
                continue
            close = df["Close"]
            last_close = float(close.iloc[-1])
            prev_close = float(close.iloc[-2])
            pdh = float(df["High"].iloc[-2])
            daily_ret = ((last_close - prev_close) / prev_close) * 100
            rs = daily_ret - spy_ret
            rvol = float(df["Volume"].iloc[-1]) / float(df["Volume"].iloc[-21:-1].mean())
            rsi = float(calculate_rsi(close, 14).iloc[-1])
            sma20 = float(close.rolling(20).mean().iloc[-1])
            day_range = float(df["High"].iloc[-1]) - float(df["Low"].iloc[-1])
            close_pos = (last_close - float(df["Low"].iloc[-1])) / day_range if day_range > 0 else 0.5

            if last_close < sma20:
                continue

            score = (
                min(rvol / 2.5, 1.0) * 30 +
                min(max((rs + 0.5) / 3.5, 0.0), 1.0) * 25 +
                (20.0 if last_close >= pdh else 0.0) +
                close_pos * 15 +
                (10.0 if 55 <= rsi <= 70 else 5.0)
            )
            rows.append({
                "מניה": t,
                "ציון Hot": round(score, 1),
                "מחיר ($)": round(last_close, 2),
                "יומי %": round(daily_ret, 2),
                "RS מול SPY %": round(rs, 2),
                "RVOL": round(rvol, 2),
                "פריצת PDH": "✅" if last_close >= pdh else "⏳",
                "RSI": round(rsi, 1)
            })
        except Exception:
            continue

    df_res = pd.DataFrame(rows).sort_values("ציון Hot", ascending=False).head(5)
    return df_res, spy_ret

def send_email(df_top, spy_ret):
    today = datetime.now().strftime("%d/%m/%Y %H:%M")
    msg = MIMEMultipart("alternative")
    msg["Subject"] = f"🔥 דוח מניות חמות יומי – Nasdaq 100 ({today})"
    msg["From"] = SENDER_EMAIL
    msg["To"] = RECEIVER_EMAIL

    table_html = df_top.to_html(index=False, border=0, justify="center")
    html = f"""
    <html dir="rtl" lang="he">
    <body style="font-family: Arial, sans-serif; direction: rtl; text-align: right;">
        <h2>🔥 5 המניות המובילות כרגע – Nasdaq 100</h2>
        <p><strong>מצב השוק (SPY):</strong> {spy_ret:+.2f}% | עודכן: {today}</p>
        {table_html}
        <p style="color: #666; font-size: 12px;">נשלח אוטומטית מהסורק שלך.</p>
    </body>
    </html>
    """
    msg.attach(MIMEText(html, "html", "utf-8"))

    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
        server.login(SENDER_EMAIL, APP_PASSWORD)
        server.sendmail(SENDER_EMAIL, RECEIVER_EMAIL, msg.as_string())
    print("המייל נשלח בהצלחה!")

if __name__ == "__main__":
    top5, spy_r = scan_top_stocks()
    if not top5.empty:
        send_email(top5, spy_r)
