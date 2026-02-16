import pandas as pd
import numpy as np

class MoonshotStrategy:
    def __init__(self, config):
        self.config = config['strategy']
        self.df = pd.DataFrame()
        
        # Params
        self.ema_period = self.config['ema_period']
        self.rsi_period = self.config['rsi_period']
        self.rsi_buy = self.config['rsi_oversold']
        self.bb_period = self.config['bb_period']
        self.bb_std = self.config['bb_std']
        self.tp_mult = self.config['tp_mult']
        self.trail_mult = self.config['trailing_mult']
        self.trail_start = self.config['trailing_start']

    def update(self, candle):
        new_row = pd.DataFrame([candle])
        self.df = pd.concat([self.df, new_row], ignore_index=True)
        
        if len(self.df) > 300:
            self.df = self.df.iloc[-300:].reset_index(drop=True)
            
        if len(self.df) < 200:
            return None 

        df = self.df.copy()
        
        # Trend
        df['ema'] = df['close'].ewm(span=self.ema_period, adjust=False).mean()
        
        # Momentum (RSI)
        delta = df['close'].diff()
        gain = (delta.where(delta > 0, 0)).rolling(self.rsi_period).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(self.rsi_period).mean()
        rs = gain / loss
        df['rsi'] = 100 - (100 / (1 + rs))
        
        # Volatility (Bollinger)
        df['bb_mid'] = df['close'].rolling(self.bb_period).mean()
        df['bb_std'] = df['close'].rolling(self.bb_period).std()
        df['bb_low'] = df['bb_mid'] - (self.bb_std * self.bb_std)
        df['bb_high'] = df['bb_mid'] + (self.bb_std * self.bb_std)
        
        # ATR (For SL/TP Sizing)
        df['prev_close'] = df['close'].shift(1)
        df['tr'] = np.maximum(
            df['high'] - df['low'],
            np.maximum(
                abs(df['high'] - df['prev_close']),
                abs(df['low'] - df['prev_close'])
            )
        )
        df['atr'] = df['tr'].rolling(14).mean()
        
        # --- Logic (Sniper Pullback) ---
        current = df.iloc[-1]
        prev = df.iloc[-2]
        
        # 1. Bullish Trend (Only Longs)
        bullish = current['close'] > current['ema']
        
        # 2. Oversold Condition (Buy Dip)
        # Price touches Lower Band OR RSI Oversold
        oversold = (current['rsi'] < self.rsi_buy) or (current['low'] <= current['bb_low'])
        
        # 3. Trigger (Bounce Back)
        # Price closes back inside Band OR RSI curls up
        bounce = (current['close'] > current['bb_low']) and (current['close'] > prev['close'])
        
        signal = None
        
        if bullish and oversold and bounce:
            atr = current['atr']
            # Tight Stop (Below Low)
            stop_loss = current['low'] - (atr * 0.5) 
            # Aggressive Target
            take_profit = current['close'] + (atr * self.tp_mult)
            
            signal = {
                "action": "long",
                "price": current['close'],
                "stop_loss": stop_loss,
                "take_profit": take_profit,
                "atr": atr,
                "timestamp": current['timestamp']
            }
            
        return signal
