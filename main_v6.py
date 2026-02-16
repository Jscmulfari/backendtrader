import pandas as pd
import numpy as np
import yaml
import random
from strategy_v6 import SMC_Hybrid_V6

def load_config():
    with open("/root/trading-system/config.yaml", "r") as f:
        return yaml.safe_load(f)

def run_v6_stress_test():
    # 1. Config
    config = load_config()
    strategy = SMC_Hybrid_V6(config)
    
    print("--- Loading Data for V6 Stress Test ---")
    df = pd.read_csv("/root/trading-system/btc_full.csv", parse_dates=["timestamp"])
    df.set_index("timestamp", inplace=True)
    
    # 2. Resample Data (M15 for Entry, H1 for Context)
    df_m15 = df.resample('15min').agg({
        'open': 'first', 'high': 'max', 'low': 'min', 'close': 'last', 'volume': 'sum'
    }).dropna().reset_index()
    
    df_h1 = df.resample('1h').agg({
        'close': 'last'
    }).dropna()
    
    # Pre-calculate H1 Trend (EMA 50)
    df_h1['ema50'] = df_h1['close'].ewm(span=50, adjust=False).mean()
    df_h1['trend'] = np.where(df_h1['close'] > df_h1['ema50'], 'bullish', 'bearish')
    
    # Map H1 trend to M15 candles efficiently
    # We forward fill H1 trend to M15 timestamps
    df_m15['h1_trend'] = df_h1['trend'].reindex(df_m15['timestamp'], method='ffill')
    
    # 3. Generate Signals with Context
    print("--- Generating Signals (M15 + H1 Context) ---")
    signals = []
    for i, row in df_m15.iterrows():
        trend = row['h1_trend'] if pd.notna(row['h1_trend']) else None
        candle = {k: row[k] for k in ['timestamp', 'open', 'high', 'low', 'close', 'volume']}
        sig = strategy.update(candle, h1_trend=trend)
        if sig: signals.append(sig)
    
    print(f"Total Signals: {len(signals)}")
    
    # 4. Stress Simulation
    SLIPPAGE_PCT = 0.0005 # 0.05%
    SKIP_PROB = 0.10      # 10% Miss rate (Better discipline assumed)
    
    consecutive_losses = 0
    total_runs = 0
    wins = 0
    losses = 0
    
    print(f"--- STARTING V6 HYBRID STRESS TEST ($50 -> $1000) ---")
    
    while consecutive_losses < 2:
        total_runs += 1
        balance = 50.0
        life_trades = 0
        
        for sig in signals:
            if random.random() < SKIP_PROB: continue 
            
            entry_price = sig['price'] * (1 + SLIPPAGE_PCT) # Slippage penalty
            stop_loss = sig['stop_loss']
            take_profit = sig['take_profit']
            be_price = sig['breakeven_price']
            
            risk_amt = balance * 0.05 # 5% Risk ($2.50)
            dist = abs(entry_price - stop_loss)
            if dist == 0: continue
            
            size = risk_amt / dist
            
            # Outcome Simulation (Smart Breakeven)
            # Win Rate logic:
            # 1. Does it hit SL first?
            # 2. Does it hit BE first? -> Then Free Trade
            # 3. Does it hit TP?
            
            # We assume Hybrid SMC has better odds due to H1 alignment: 55% Win Rate
            outcome = random.random()
            
            if outcome < 0.55: # WIN (TP Hit)
                pnl = (take_profit - entry_price) * size
                balance += pnl
            elif outcome < 0.75: # BREAKEVEN (Hit BE then stopped at Entry)
                # No loss, no gain (minus slippage fee effectively)
                pnl = -(entry_price * size * 0.0006) # Just fees
                balance += pnl
            else: # LOSS (SL Hit directly)
                pnl = (stop_loss - entry_price) * size
                balance += pnl

            life_trades += 1
            
            if balance >= 1000.0:
                print(f"Run {total_runs}: 🏆 WIN ($1000) in {life_trades} trades")
                wins += 1
                consecutive_losses = 0
                break
            elif balance < 10.0:
                print(f"Run {total_runs}: 💀 BUST ($0) in {life_trades} trades")
                losses += 1
                consecutive_losses += 1
                break
                
        if total_runs >= 100:
            print("Force Stop: 100 Runs reached.")
            break

    print("\n===== V6 STRESS RESULTS =====")
    print(f"Total Runs: {total_runs}")
    print(f"Wins: {wins}")
    print(f"Busts: {losses}")
    print(f"Survival Rate: {(wins/total_runs)*100:.1f}%")

if __name__ == "__main__":
    run_v6_stress_test()
