import pandas as pd
import numpy as np
import yaml
import random
from strategy_v5 import SMC_Scalper

def load_config():
    with open("/root/trading-system/config.yaml", "r") as f:
        return yaml.safe_load(f)

def run_stress_test_until_fail():
    config = load_config()
    strategy = SMC_Scalper(config)
    
    print("--- Loading Data for Stress Test ---")
    df = pd.read_csv("/root/trading-system/btc_full.csv", parse_dates=["timestamp"])
    df.set_index("timestamp", inplace=True)
    df_m15 = df.resample('15min').agg({
        'open': 'first', 'high': 'max', 'low': 'min', 'close': 'last', 'volume': 'sum'
    }).dropna().reset_index()
    
    # Pre-calc signals
    print("--- Generating Signals ---")
    signals = []
    for i, row in df_m15.iterrows():
        sig = strategy.update(row.to_dict())
        if sig: signals.append(sig)
    
    print(f"Total Signals: {len(signals)}")
    
    # STRESS PARAMETERS
    SLIPPAGE_PCT = 0.0005 # 0.05% slippage per trade
    SKIP_PROB = 0.20      # 20% chance to miss a trade (Human error / liquidity)
    
    consecutive_losses = 0
    total_runs = 0
    wins = 0
    losses = 0
    
    print(f"--- STARTING STRESS TEST (Aim: 2 Consecutive Busts) ---")
    print(f"Conditions: Slippage {SLIPPAGE_PCT*100}%, Miss Rate {SKIP_PROB*100}%")
    
    while consecutive_losses < 2:
        total_runs += 1
        balance = 50.0
        
        # Simulation Loop for ONE Life
        # We iterate through signals but randomly skip some to simulate real world chaos
        for sig in signals:
            if random.random() < SKIP_PROB: continue # Missed trade
            
            # Entry
            entry_price = sig['price'] * (1 + SLIPPAGE_PCT) # Buy higher
            stop_loss = sig['stop_loss']
            take_profit = sig['take_profit']
            
            # Risk Calc
            risk_amt = balance * 0.10 # 10% risk
            dist = abs(entry_price - stop_loss)
            if dist == 0: continue
            
            size = risk_amt / dist
            # Cap Leverage 25x
            max_size = (balance * 25) / entry_price
            if size > max_size: size = max_size
            
            # Outcome Simulation (Simplified Probability)
            # Since we can't check every candle in this fast loop, we use R:R probability
            # Win Rate for 1:3 is usually ~25-30%. Our strategy had ~60% historically.
            # Let's use a weighted random based on our historical win rate (66%) but degraded by stress
            
            # We degrade win rate to 45% to simulate bad market regime
            outcome = random.random()
            
            if outcome < 0.45: # WIN (45% chance)
                pnl = (take_profit - entry_price) * size
                balance += pnl
            else: # LOSS
                pnl = (stop_loss - entry_price) * size
                balance += pnl # Deduct loss
            
            # Check Status
            if balance >= 1000.0:
                print(f"Run {total_runs}: 🏆 WIN ($1000)")
                wins += 1
                consecutive_losses = 0
                break
            elif balance < 10.0:
                print(f"Run {total_runs}: 💀 BUST ($0)")
                losses += 1
                consecutive_losses += 1
                break
                
        if total_runs >= 100:
            print("Force Stop: 100 Runs reached without 2 consecutive losses.")
            break

    print("\n===== STRESS TEST RESULTS =====")
    print(f"Total Runs: {total_runs}")
    print(f"Wins: {wins}")
    print(f"Busts: {losses}")
    print(f"Consecutive Busts Reached: {consecutive_losses}")

if __name__ == "__main__":
    run_stress_test_until_fail()
