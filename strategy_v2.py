import pandas as pd
import numpy as np

class TrendStrategy:
    def __init__(self, config):
        self.config = config['strategy']
        self.df = pd.DataFrame()
        
        # Params
        self.ema_period = self.config['ema_period']
        self.lookback = self.config['breakout_lookback']
        self.macd_fast = self.config['macd_fast']
        self.macd_slow = self.config['macd_slow']
        self.macd_sig = self.config['macd_signal']
        self.sl_mult = self.config['stop_atr_mult']
        self.trail_mult = self.config['trailing_mult']
        self.trail_start = self.config['trailing_start']

    def update(self, candle):
        # 1. Add Data (Efficiently)
        new_row = pd.DataFrame([candle])
        self.df = pd.concat([self.df, new_row], ignore_index=True)
        
        # Keep window (400 candles)
        if len(self.df) > 400:
            self.df = self.df.iloc[-400:].reset_index(drop=True)
            
        if len(self.df) < 200:
            return None # Waiting for EMA

        # 2. Calculate Indicators
        df = self.df.copy()
        
        # Trend
        df['ema'] = df['close'].ewm(span=self.ema_period, adjust=False).mean()
        
        # Momentum (MACD)
        ema_fast = df['close'].ewm(span=self.macd_fast, adjust=False).mean()
        ema_slow = df['close'].ewm(span=self.macd_slow, adjust=False).mean()
        df['macd'] = ema_fast - ema_slow
        df['signal'] = df['macd'].ewm(span=self.macd_sig, adjust=False).mean()
        df['hist'] = df['macd'] - df['signal']
        
        # Volatility (ATR) & ADX
        df['prev_close'] = df['close'].shift(1)
        df['tr'] = np.maximum(
            df['high'] - df['low'],
            np.maximum(
                abs(df['high'] - df['prev_close']),
                abs(df['low'] - df['prev_close'])
            )
        )
        df['atr'] = df['tr'].rolling(14).mean()
        
        # ADX Calculation
        df['up_move'] = df['high'] - df['high'].shift(1)
        df['down_move'] = df['low'].shift(1) - df['low']
        df['plus_dm'] = np.where((df['up_move'] > df['down_move']) & (df['up_move'] > 0), df['up_move'], 0)
        df['minus_dm'] = np.where((df['down_move'] > df['up_move']) & (df['down_move'] > 0), df['down_move'], 0)
        df['plus_di'] = 100 * (df['plus_dm'].rolling(14).mean() / df['atr'])
        df['minus_di'] = 100 * (df['minus_dm'].rolling(14).mean() / df['atr'])
        df['dx'] = 100 * abs(df['plus_di'] - df['minus_di']) / (df['plus_di'] + df['minus_di'])
        df['adx'] = df['dx'].rolling(14).mean()

        # Volume MA
        df['vol_ma'] = df['volume'].rolling(20).mean()
        
        # Structure (Donchian/Breakout)
        df['max_prev'] = df['high'].rolling(self.lookback).max().shift(1)
        
        # 3. Logic
        current = df.iloc[-1]
        prev = df.iloc[-2]
        
        # Condition 1: Long Trend (Price > EMA)
        uptrend = current['close'] > current['ema']
        
        # Condition 2: Momentum (Histogram Positive & Rising)
        momentum = current['hist'] > 0 and current['hist'] > prev['hist']
        
        # Condition 3: Breakout (Close > Recent High)
        breakout = current['close'] > current['max_prev']
        
        # Condition 4: FILTERS (ADX > 25 & Volume > Vol_MA)
        strong_trend = current['adx'] > 25
        volume_confirm = current['volume'] > current['vol_ma']
        
        # V2.2: LIQUIDITY HUNTING LOGIC
        # Identify Key Liquidity Zones (Swing Highs from H4 context)
        # We look for "Clean Highs" (Equal Highs or Major Pivot)
        
        # Calculate recent Swing High (Highest of last 50 candles) as Magnet
        # If we are close to it but haven't taken it, it's a target.
        major_high = df['high'].rolling(50).max().iloc[-1]
        dist_to_liq = (major_high - current['close']) / current['close']
        
        # Only enter if we have room to run to liquidity (Space > 1%)
        # Or if we just swept it (Momentum breakout)
        
        signal = None
        
        if uptrend and momentum and breakout and strong_trend and volume_confirm:
            atr = current['atr']
            stop_dist = atr * 1.5
            
            # Target the Liquidity Zone (or extended if broken)
            # TP is dynamic: If Major High is close, target it. Else standard trail.
            
            signal = {
                "action": "long",
                "price": current['close'],
                "stop_loss": current['close'] - stop_dist,
                "atr": atr, 
                "liquidity_target": major_high, # Metadata for TP logic
                "timestamp": current['timestamp']
            }
            
        return signal

    def check_exit(self, position, candle):
        # 4. Trailing Stop Logic
        current_price = candle['close']
        entry_price = position['entry_price']
        stop_price = position['stop_loss']
        atr = position.get('atr', 0) # Fallback if missing
        
        pnl_r = (current_price - entry_price) / (entry_price - stop_price) if atr > 0 else 0
        
        # Activate Trailing after +1R
        new_stop = stop_price
        if pnl_r >= self.trail_start:
            potential_stop = current_price - (atr * self.trail_mult)
            new_stop = max(stop_price, potential_stop) # Only move up
            
        return new_stop
