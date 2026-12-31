import os
import pandas as pd
import requests


def compute_rsi(series: pd.Series, period: int = 14) -> pd.Series:
    delta = series.diff()
    gain = delta.clip(lower=0).rolling(period).mean()
    loss = (-delta.clip(upper=0)).rolling(period).mean()
    rs = gain / loss.replace(0, pd.NA)
    return 100 - (100 / (1 + rs))


def analyze_eurusd(symbol: str = "EUR/USD", interval: str = "5min") -> dict:
    api_key = os.getenv("TWELVE_DATA_KEY", "").strip()
    if not api_key:
        return {"signal": "HOLD", "reason": "Missing TWELVE_DATA_KEY"}

    url = "https://api.twelvedata.com/time_series"
    params = {
        "symbol": symbol,
        "interval": interval,
        "outputsize": 100,
        "apikey": api_key,
    }

    response = requests.get(url, params=params, timeout=20)
    response.raise_for_status()
    payload = response.json()

    values = payload.get("values")
    if not values:
        msg = payload.get("message", "No candle data returned")
        return {"signal": "HOLD", "reason": f"API error: {msg}"}

    df = pd.DataFrame(values)
    df["datetime"] = pd.to_datetime(df["datetime"])
    df = df.sort_values("datetime").reset_index(drop=True)

    for col in ("open", "high", "low", "close"):
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df.dropna(subset=["close"])

    if len(df) < 30:
        return {"signal": "HOLD", "reason": "Not enough candles"}

    df["ema_fast"] = df["close"].ewm(span=9, adjust=False).mean()
    df["ema_slow"] = df["close"].ewm(span=21, adjust=False).mean()
    df["rsi"] = compute_rsi(df["close"], 14)

    last = df.iloc[-1]
    prev = df.iloc[-2]

    signal = "HOLD"
    reason = "No aligned setup"

    if (
        prev["ema_fast"] <= prev["ema_slow"]
        and last["ema_fast"] > last["ema_slow"]
        and pd.notna(last["rsi"])
        and last["rsi"] < 70
    ):
        signal = "BUY"
        reason = "EMA 9/21 bullish cross with RSI < 70"
    elif (
        prev["ema_fast"] >= prev["ema_slow"]
        and last["ema_fast"] < last["ema_slow"]
        and pd.notna(last["rsi"])
        and last["rsi"] > 30
    ):
        signal = "SELL"
        reason = "EMA 9/21 bearish cross with RSI > 30"

    return {
        "symbol": symbol,
        "interval": interval,
        "price": round(float(last["close"]), 5),
        "ema_fast": round(float(last["ema_fast"]), 5),
        "ema_slow": round(float(last["ema_slow"]), 5),
        "rsi": round(float(last["rsi
