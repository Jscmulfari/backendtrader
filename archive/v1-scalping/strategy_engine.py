import pandas as pd
import numpy as np

DATA = pd.read_csv("btc_full.csv", parse_dates=["timestamp"])


def run_backtest(params, start, end):

    df = DATA[(DATA["timestamp"] >= start) & (DATA["timestamp"] <= end)].copy()

    # === Indicadores ===
    df["ema200"] = df["close"].ewm(span=200, adjust=False).mean()

    df["prev_close"] = df["close"].shift(1)
    df["tr"] = np.maximum(
        df["high"] - df["low"],
        np.maximum(
            abs(df["high"] - df["prev_close"]),
            abs(df["low"] - df["prev_close"])
        )
    )

    df["atr"] = df["tr"].rolling(14).mean()
    df["atr_mean"] = df["atr"].rolling(params["compression_lookback"]).mean()

    df["up_move"] = df["high"] - df["high"].shift(1)
    df["down_move"] = df["low"].shift(1) - df["low"]

    df["+dm"] = np.where(
        (df["up_move"] > df["down_move"]) & (df["up_move"] > 0),
        df["up_move"],
        0
    )
    df["-dm"] = np.where(
        (df["down_move"] > df["up_move"]) & (df["down_move"] > 0),
        df["down_move"],
        0
    )

    df["+di"] = 100 * (df["+dm"].rolling(14).mean() / df["atr"])
    df["-di"] = 100 * (df["-dm"].rolling(14).mean() / df["atr"])
    df["dx"] = 100 * abs(df["+di"] - df["-di"]) / (df["+di"] + df["-di"])
    df["adx"] = df["dx"].rolling(14).mean()

    df["maxN"] = df["high"].rolling(params["breakout_window"]).max()
    df["minN"] = df["low"].rolling(params["breakout_window"]).min()

    balance = 10000
    peak = balance
    trades = []
    position = None

    for i in range(200, len(df)):
        row = df.iloc[i]

        if position:
            if position["side"] == "long":
                if row["low"] <= position["stop"]:
                    pnl = -position["risk"]
                    balance += pnl
                    trades.append(pnl)
                    position = None
                elif row["high"] >= position["target"]:
                    pnl = position["risk"] * params["rr_target_multiplier"]
                    balance += pnl
                    trades.append(pnl)
                    position = None

            elif position["side"] == "short":
                if row["high"] >= position["stop"]:
                    pnl = -position["risk"]
                    balance += pnl
                    trades.append(pnl)
                    position = None
                elif row["low"] <= position["target"]:
                    pnl = position["risk"] * params["rr_target_multiplier"]
                    balance += pnl
                    trades.append(pnl)
                    position = None

        if not position:

            compression = row["atr"] < row["atr_mean"]

            if (
                compression
                and row["adx"] > params["adx_threshold"]
                and row["close"] > row["ema200"]
                and row["close"] > df.iloc[i-1]["maxN"]
            ):
                stop = row["close"] - params["atr_stop_multiplier"] * row["atr"]
                risk = balance * 0.01
                target = row["close"] + (row["close"] - stop) * params["rr_target_multiplier"]

                position = {"side": "long", "stop": stop, "target": target, "risk": risk}

            elif (
                compression
                and row["adx"] > params["adx_threshold"]
                and row["close"] < row["ema200"]
                and row["close"] < df.iloc[i-1]["minN"]
            ):
                stop = row["close"] + params["atr_stop_multiplier"] * row["atr"]
                risk = balance * 0.01
                target = row["close"] - (stop - row["close"]) * params["rr_target_multiplier"]

                position = {"side": "short", "stop": stop, "target": target, "risk": risk}

        peak = max(peak, balance)

    if len(trades) < 50:
        return None

    wins = [t for t in trades if t > 0]
    losses = [t for t in trades if t < 0]

    if not losses:
        return None

    return {
        "return_pct": (balance - 10000) / 10000,
        "max_drawdown": (peak - balance) / peak,
        "profit_factor": abs(sum(wins) / sum(losses)),
        "trades": len(trades)
    }
