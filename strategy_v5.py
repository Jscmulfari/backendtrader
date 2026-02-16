import pandas as pd
import numpy as np

class SMC_Scalper:
    def __init__(self, config):
        self.config = config['strategy']
        self.df = pd.DataFrame()
        
        # Params
        self.ema_period = self.config['ema_period']
        self.fvg_min = self.config['fvg_min_size']
        self.fvg_max = self.config['fvg_max_size']
        self.sl_buf = self.config['sl_buffer']
        self.tp_r = self.config['tp_r']
        self.trail_start = self.config['trailing_start']
        self.trail_mult = self.config['trailing_mult']
        
        # FVG Memory
        self.fvgs = [] # List of Active FVGs

    def update(self, candle):
        new_row = pd.DataFrame([candle])
        self.df = pd.concat([self.df, new_row], ignore_index=True)
        
        if len(self.df) > 500:
            self.df = self.df.iloc[-500:].reset_index(drop=True)
            
        if len(self.df) < 50:
            return None 

        df = self.df.copy()
        
        # Trend
        df['ema'] = df['close'].ewm(span=self.ema_period, adjust=False).mean()
        df['atr'] = (df['high'] - df['low']).rolling(14).mean()
        
        # --- SMC Logic (FVG Detection) ---
        current = df.iloc[-1]
        c1 = df.iloc[-2] # Recent Candle (Completed)
        c2 = df.iloc[-3]
        c3 = df.iloc[-4]
        
        # 1. Detect New FVG (Gap between Wick 3 and Wick 1)
        # Bullish: High of Candle 3 < Low of Candle 1
        bullish_fvg_gap = c1['low'] - c3['high']
        is_bullish_fvg = (bullish_fvg_gap > (current['close'] * self.fvg_min)) and \
                         (bullish_fvg_gap < (current['close'] * self.fvg_max)) and \
                         (c2['close'] > c2['open']) # Green Imbalance Candle
        
        # Bearish: Low of Candle 3 > High of Candle 1
        bearish_fvg_gap = c3['low'] - c1['high']
        is_bearish_fvg = (bearish_fvg_gap > (current['close'] * self.fvg_min)) and \
                         (bearish_fvg_gap < (current['close'] * self.fvg_max)) and \
                         (c2['close'] < c2['open']) # Red Imbalance Candle

        # Store Valid FVGs
        if is_bullish_fvg:
            self.fvgs.append({
                "type": "bullish",
                "entry": c3['high'], # Top of FVG (Discount)
                "stop": c2['low'],   # Bottom of Imbalance Candle (Invalidation)
                "created_at": current['timestamp'],
                "active": True
            })
            
        if is_bearish_fvg:
            self.fvgs.append({
                "type": "bearish",
                "entry": c3['low'],  # Bottom of FVG (Premium)
                "stop": c2['high'],  # Top of Imbalance Candle
                "created_at": current['timestamp'],
                "active": True
            })
            
        # Clean Old FVGs (> 24h or Filled)
        cutoff = current['timestamp'] - pd.Timedelta(hours=24)
        self.fvgs = [f for f in self.fvgs if f['created_at'] > cutoff and f['active']]
        
        # --- Check for Mitigation (Entry Trigger) ---
        signal = None
        trend_long = current['close'] > current['ema']
        trend_short = current['close'] < current['ema']
        
        for fvg in reversed(self.fvgs): # Check newest first
            # Long Setup
            if fvg['type'] == "bullish" and trend_long:
                # Price dips into FVG zone
                if current['low'] <= fvg['entry'] and current['low'] > fvg['stop']:
                    risk = fvg['entry'] - fvg['stop']
                    target = fvg['entry'] + (risk * self.tp_r)
                    
                    signal = {
                        "action": "long",
                        "price": fvg['entry'], # Limit Entry assumption
                        "stop_loss": fvg['stop'] - (current['close'] * self.sl_buf),
                        "take_profit": target,
                        "atr": current['atr'],
                        "timestamp": current['timestamp']
                    }
                    fvg['active'] = False # Consumed
                    break
            
            # Short Setup
            elif fvg['type'] == "bearish" and trend_short:
                # Price rallies into FVG zone
                if current['high'] >= fvg['entry'] and current['high'] < fvg['stop']:
                    risk = fvg['stop'] - fvg['entry']
                    target = fvg['entry'] - (risk * self.tp_r)
                    
                    signal = {
                        "action": "short",
                        "price": fvg['entry'], # Limit Entry assumption
                        "stop_loss": fvg['stop'] + (current['close'] * self.sl_buf),
                        "take_profit": target,
                        "atr": current['atr'],
                        "timestamp": current['timestamp']
                    }
                    fvg['active'] = False # Consumed
                    break
            
        return signal
