import pandas as pd
import numpy as np

class CompressionBreakoutStrategy:
    def __init__(self, config):
        self.config = config['strategy']
        self.history = []
        self.df = pd.DataFrame()
        
        # Parameters
        self.ema_period = self.config.get('ema_period', 200)
        self.atr_period = self.config.get('atr_period', 14)
        self.adx_period = self.config.get('adx_period', 14)
        self.adx_threshold = self.config.get('adx_threshold', 25)
        self.comp_period = self.config.get('compression_period', 50)
        self.donchian_window = self.config.get('donchian_window', 20)
        
        # Risk Multipliers
        self.sl_mult = self.config.get('stop_atr_mult', 1.5)
        self.tp_mult = self.config.get('target_atr_mult', 3.0)

    def update(self, candle):
        """
        Process a new candle and return a signal.
        candle: dict or pandas Series with keys 'timestamp', 'open', 'high', 'low', 'close', 'volume'
        """
        # Append new candle to DataFrame efficiently
        new_row = pd.DataFrame([candle])
        self.df = pd.concat([self.df, new_row], ignore_index=True)

        # Maintain a rolling window to prevent memory bloat (need enough for indicators)
        # Max needed: EMA200 + some buffer
        if len(self.df) > 400:
            self.df = self.df.iloc[-400:].reset_index(drop=True)
            
        if len(self.df) < self.ema_period:
            return None # Not enough data

        # --- Indicator Calculation ---
        df = self.df.copy()

        # 1. EMA 200 (Trend Filter)
        df['ema'] = df['close'].ewm(span=self.ema_period, adjust=False).mean()

        # 2. ATR (Volatility)
        df['prev_close'] = df['close'].shift(1)
        df['tr'] = np.maximum(
            df['high'] - df['low'],
            np.maximum(
                abs(df['high'] - df['prev_close']),
                abs(df['low'] - df['prev_close'])
            )
        )
        df['atr'] = df['tr'].rolling(self.atr_period).mean()
        df['atr_ma'] = df['atr'].rolling(self.comp_period).mean()

        # 3. ADX (Trend Strength)
        df['up_move'] = df['high'] - df['high'].shift(1)
        df['down_move'] = df['low'].shift(1) - df['low']
        
        df['+dm'] = np.where((df['up_move'] > df['down_move']) & (df['up_move'] > 0), df['up_move'], 0)
        df['-dm'] = np.where((df['down_move'] > df['up_move']) & (df['down_move'] > 0), df['down_move'], 0)
        
        df['+di'] = 100 * (df['+dm'].rolling(self.adx_period).mean() / df['atr'])
        df['-di'] = 100 * (df['-dm'].rolling(self.adx_period).mean() / df['atr'])
        df['dx'] = 100 * abs(df['+di'] - df['-di']) / (df['+di'] + df['-di'])
        df['adx'] = df['dx'].rolling(self.adx_period).mean()

        # 4. Donchian Channel (Breakout Levels)
        # Shifted by 1 to avoid look-ahead bias if using current candle for signal
        df['max_prev'] = df['high'].rolling(self.donchian_window).max().shift(1)
        df['min_prev'] = df['low'].rolling(self.donchian_window).min().shift(1)

        # --- Logic Evaluation ---
        current = df.iloc[-1]
        prev = df.iloc[-2] # Ensure crossover logic if needed, or just current state

        # Compression Condition: Current Volatility < Average Volatility
        is_compressed = current['atr'] < current['atr_ma']
        
        # Trend Strength Condition
        strong_trend = current['adx'] > self.adx_threshold

        signal = None
        stop_loss = 0.0
        take_profit = 0.0

        if is_compressed and strong_trend:
            
            # LONG Signal
            # 1. Price above EMA 200
            # 2. Price breaks above recent High
            if current['close'] > current['ema'] and current['close'] > current['max_prev']:
                signal = "long"
                stop_loss = current['close'] - (self.sl_mult * current['atr'])
                take_profit = current['close'] + (self.tp_mult * current['atr'])

            # SHORT Signal
            # 1. Price below EMA 200
            # 2. Price breaks below recent Low
            elif current['close'] < current['ema'] and current['close'] < current['min_prev']:
                signal = "short"
                stop_loss = current['close'] + (self.sl_mult * current['atr'])
                take_profit = current['close'] - (self.tp_mult * current['atr'])

        if signal:
            return {
                "signal": signal,
                "price": current['close'],
                "stop_loss": stop_loss,
                "take_profit": take_profit,
                "atr": current['atr']
            }
        
        return None
