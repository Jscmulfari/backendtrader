import pandas as pd
import numpy as np

class SMC_Hybrid_V6:
    def __init__(self, config):
        self.config = config['strategy']
        self.df = pd.DataFrame()
        
        # Params
        self.ema_h1_period = self.config['ema_h1_period']
        self.fvg_min = self.config['fvg_min_size']
        self.fvg_max = self.config['fvg_max_size']
        self.sl_buf = self.config['sl_buffer']
        self.tp_r = self.config['tp_r']
        self.be_r = self.config.get('breakeven_r', 1.0)
        
        # FVG Memory
        self.fvgs = [] 

    def update(self, candle, h1_trend=None):
        new_row = pd.DataFrame([candle])
        self.df = pd.concat([self.df, new_row], ignore_index=True)
        
        if len(self.df) > 200:
            self.df = self.df.iloc[-200:].reset_index(drop=True)
            
        if len(self.df) < 50:
            return None 

        df = self.df.copy()
        
        # Trend
        df['ema'] = df['close'].ewm(span=20, adjust=False).mean()
        df['atr'] = (df['high'] - df['low']).rolling(14).mean()
        
        current = df.iloc[-1]
        prev = df.iloc[-2]
        
        signal = None
        
        # LONG: H1 Bull + M15 Pullback to EMA20
        if h1_trend == "bullish":
            # Price touches EMA 20 and bounces
            if (current['low'] <= current['ema']) and (current['close'] > current['ema']):
                atr = current['atr']
                sl_dist = atr * 1.5
                tp_dist = atr * 3.0
                
                signal = {
                    "action": "long",
                    "price": current['close'],
                    "stop_loss": current['close'] - sl_dist,
                    "take_profit": current['close'] + tp_dist,
                    "breakeven_price": current['close'] + sl_dist, # 1R
                    "timestamp": current['timestamp']
                }

        # SHORT: H1 Bear + M15 Pullback to EMA20
        elif h1_trend == "bearish":
            # Price touches EMA 20 and rejects
            if (current['high'] >= current['ema']) and (current['close'] < current['ema']):
                atr = current['atr']
                sl_dist = atr * 1.5
                tp_dist = atr * 3.0
                
                signal = {
                    "action": "short",
                    "price": current['close'],
                    "stop_loss": current['close'] + sl_dist,
                    "take_profit": current['close'] - tp_dist,
                    "breakeven_price": current['close'] - sl_dist, # 1R
                    "timestamp": current['timestamp']
                }
            
        return signal
