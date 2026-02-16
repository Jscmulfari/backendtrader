import pandas as pd
import numpy as np
from itertools import product
import yaml

def optimize():
    print("--- Loading Data ---")
    df = pd.read_csv("/root/trading-system/btc_full.csv", parse_dates=["timestamp"])
    df.sort_values("timestamp", inplace=True)
    df.reset_index(drop=True, inplace=True)
    
    # Filter Data (Oct 2024 - Present)
    df = df[df['timestamp'] >= '2024-10-01'].copy()
    print(f"Data loaded: {len(df)} candles")

    # --- Pre-calculate Indicators (Vectorized) ---
    print("Calculating base indicators...")
    
    # EMA 200
    df['ema200'] = df['close'].ewm(span=200, adjust=False).mean()
    
    # ATR
    df['prev_close'] = df['close'].shift(1)
    df['tr'] = np.maximum(
        df['high'] - df['low'],
        np.maximum(
            abs(df['high'] - df['prev_close']),
            abs(df['low'] - df['prev_close'])
        )
    )
    df['atr'] = df['tr'].rolling(14).mean()
    df['atr_ma'] = df['atr'].rolling(50).mean() # Compression check
    
    # ADX
    df['up_move'] = df['high'] - df['high'].shift(1)
    df['down_move'] = df['low'].shift(1) - df['low']
    df['plus_dm'] = np.where((df['up_move'] > df['down_move']) & (df['up_move'] > 0), df['up_move'], 0)
    df['minus_dm'] = np.where((df['down_move'] > df['up_move']) & (df['down_move'] > 0), df['down_move'], 0)
    
    df['plus_di'] = 100 * (df['plus_dm'].rolling(14).mean() / df['atr'])
    df['minus_di'] = 100 * (df['minus_dm'].rolling(14).mean() / df['atr'])
    df['dx'] = 100 * abs(df['plus_di'] - df['minus_di']) / (df['plus_di'] + df['minus_di'])
    df['adx'] = df['dx'].rolling(14).mean()
    
    # --- Optimization Grid ---
    param_grid = {
        'adx_thresh': [20, 25, 30],
        'donchian': [20, 50, 100],
        'stop_mult': [1.5, 2.0],
        'tp_mult': [2.0, 3.0, 4.0]
    }
    
    keys, values = zip(*param_grid.items())
    combinations = [dict(zip(keys, v)) for v in product(*values)]
    
    print(f"Optimizing {len(combinations)} combinations...")
    
    best_equity = -float('inf')
    best_params = {}
    
    # --- Fast Loop ---
    # Convert to numpy arrays for speed
    close_arr = df['close'].values
    high_arr = df['high'].values
    low_arr = df['low'].values
    ema_arr = df['ema200'].values
    atr_arr = df['atr'].values
    atr_ma_arr = df['atr_ma'].values
    adx_arr = df['adx'].values
    
    # Pre-calculate Donchian Highs/Lows for different windows
    donchian_highs = {w: df['high'].rolling(w).max().shift(1).values for w in [20, 50, 100]}
    donchian_lows = {w: df['low'].rolling(w).min().shift(1).values for w in [20, 50, 100]}
    
    for idx, params in enumerate(combinations):
        balance = 10000.0
        position = None # {'side', 'entry', 'stop', 'tp', 'size'}
        trades = 0
        wins = 0
        
        adx_th = params['adx_thresh']
        donch_w = params['donchian']
        sl_m = params['stop_mult']
        tp_m = params['tp_mult']
        
        donch_h = donchian_highs[donch_w]
        donch_l = donchian_lows[donch_w]
        
        # Iterate array
        for i in range(200, len(close_arr)):
            current_close = close_arr[i]
            current_high = high_arr[i]
            current_low = low_arr[i]
            
            # 1. Manage Position
            if position:
                pnl = 0
                exit = False
                
                if position['side'] == 'long':
                    if current_low <= position['stop']:
                        pnl = (position['stop'] - position['entry']) * position['size']
                        exit = True
                    elif current_high >= position['tp']:
                        pnl = (position['tp'] - position['entry']) * position['size']
                        exit = True
                else: # short
                    if current_high >= position['stop']:
                        pnl = (position['entry'] - position['stop']) * position['size']
                        exit = True
                    elif current_low <= position['tp']:
                        pnl = (position['entry'] - position['tp']) * position['size']
                        exit = True
                        
                if exit:
                    balance += pnl
                    if pnl > 0: wins += 1
                    trades += 1
                    position = None
                    if balance < 5000: break # Bust
            
            # 2. Check Signal
            if not position:
                current_atr = atr_arr[i]
                current_atr_ma = atr_ma_arr[i]
                current_adx = adx_arr[i]
                current_ema = ema_arr[i]
                
                # Compression + Trend Strength
                if current_atr < current_atr_ma and current_adx > adx_th:
                    
                    # Long
                    if current_close > current_ema and current_close > donch_h[i]:
                        sl = current_close - (sl_m * current_atr)
                        tp = current_close + (tp_m * current_atr)
                        risk = balance * 0.01
                        dist = abs(current_close - sl)
                        if dist > 0:
                            size = risk / dist
                            position = {'side': 'long', 'entry': current_close, 'stop': sl, 'tp': tp, 'size': size}
                            
                    # Short
                    elif current_close < current_ema and current_close < donch_l[i]:
                        sl = current_close + (sl_m * current_atr)
                        tp = current_close - (tp_m * current_atr)
                        risk = balance * 0.01
                        dist = abs(current_close - sl)
                        if dist > 0:
                            size = risk / dist
                            position = {'side': 'short', 'entry': current_close, 'stop': sl, 'tp': tp, 'size': size}

        if balance > best_equity:
            best_equity = balance
            best_params = params
            print(f"New Best: ${balance:.2f} | {params}")

    print("\n===== OPTIMIZATION COMPLETE =====")
    print(f"Best Equity: ${best_equity:.2f}")
    print(f"Best Params: {best_params}")
    
    # Update Config
    with open("config.yaml", "r") as f:
        config = yaml.safe_load(f)
        
    config['strategy']['adx_threshold'] = best_params['adx_thresh']
    config['strategy']['donchian_window'] = best_params['donchian']
    config['strategy']['stop_atr_mult'] = best_params['stop_mult']
    config['strategy']['target_atr_mult'] = best_params['tp_mult']
    
    with open("config.yaml", "w") as f:
        yaml.dump(config, f)

if __name__ == "__main__":
    optimize()
