import pandas as pd
import numpy as np


class RegimeDetector:
    def __init__(self, adx_threshold=20, atr_multiplier=1.5):
        self.adx_threshold = adx_threshold
        self.atr_multiplier = atr_multiplier
        self.df = pd.DataFrame()

    def update(self, candle):
        self.df = pd.concat([self.df, pd.DataFrame([candle])], ignore_index=True)

        if len(self.df) < 200:
            return None

        # Compute indicators only on rolling window
        df = self.df.tail(300).copy()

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

        last = df.iloc[-1]

        # High volatility regime
        if last["atr"] > df["atr"].mean() * self.atr_multiplier:
            return "high_vol"

        # Trend regime
        if last["adx"] > self.adx_threshold:
            if last["close"] > last["ema200"]:
                return "trend_up"
            else:
                return "trend_down"

        return "range"
