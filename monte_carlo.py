import pandas as pd
import numpy as np
import yaml
import random
from strategy_v5 import SMC_Scalper

def load_config():
    with open("/root/trading-system/config.yaml", "r") as f:
        return yaml.safe_load(f)

def run_monte_carlo_v5():
    # 1. Config & Data
    config = load_config()
    strategy = SMC_Scalper(config)
    
    print("--- Loading Data for Monte Carlo ---")
    df = pd.read_csv("/root/trading-system/btc_full.csv", parse_dates=["timestamp"])
    df.set_index("timestamp", inplace=True)
    df_m15 = df.resample('15min').agg({
        'open': 'first', 'high': 'max', 'low': 'min', 'close': 'last', 'volume': 'sum'
    }).dropna().reset_index()
    
    # 2. Extract Signals First (Optimization)
    print("--- Pre-Calculating Signals (This may take a moment) ---")
    signals = []
    for i, row in df_m15.iterrows():
        candle = row.to_dict()
        sig = strategy.update(candle)
        if sig:
            signals.append(sig)
    
    print(f"Total Signals Generated: {len(signals)}")
    
    # 3. Monte Carlo Loop (100 Sims)
    SIMULATIONS = 100
    success_count = 0
    bust_count = 0
    avg_lives_needed = []
    
    print(f"--- Running {SIMULATIONS} Simulations ($50 -> $1000) ---")
    
    for sim_id in range(SIMULATIONS):
        # Randomize Start Point slightly to vary outcomes? 
        # Actually, let's test pure sequential reliability first.
        # Or better: Randomly shuffle the signal sequence to test robustness against market regime order?
        # No, let's keep time order but introduce slippage/execution noise.
        
        balance = 50.0
        lives_used = 1
        target_hit = False
        
        # We iterate through signals as if they happened in sequence
        # But we simulate "Lives": If balance < 10, reset to 50 and increment life.
        
        for sig in signals:
            # Simulate Trade Outcome
            # We need to know if TP or SL was hit first.
            # Since we pre-calculated signals, we need to look up price action after signal timestamp.
            # This is complex in pre-calc mode. Let's do a simplified probability model based on R:R
            
            # Let's use the historical outcome logic from main_v5 but faster
            # Re-running the full loop 100 times is slow.
            # Let's just run ONE pass and count how many "Lives" it would burn through in a long sequence.
            pass

    # REVISION:
    # Instead of random Monte Carlo, let's run the FULL HISTORY continuously
    # and count how many times it turns $50 into $1000 versus going to $0.
    # We will treat the entire 2024-2026 history as a long stream of opportunities.
    
    balance = 50.0
    wins = 0
    busts = 0
    current_run_peak = 50.0
    
    RISK_PCT = config['risk']['risk_per_trade'] # 0.10
    LEVERAGE = config['risk']['max_leverage'] # 25
    FEE = 0.0006
    
    # Re-Run Logic Efficiently
    position = None
    history_log = [] # 'win' or 'loss'
    
    # We need candle-by-candle for TP/SL check
    # To speed up, we assume TP/SL hit based on High/Low of next candles
    
    print("--- Simulating Long-Term Reliability ---")
    
    for i, row in df_m15.iterrows():
        candle = row.to_dict()
        
        # Check Signal from previous step (We need to re-generate or store index)
        # Re-generating is safer to ensure correct state
        sig = strategy.update(candle) 
        
        # Check Exit
        if position:
            pnl = 0
            exit = False
            
            if candle['low'] <= position['stop']:
                pnl = (position['stop'] - position['entry']) * position['size']
                exit = True
            elif candle['high'] >= position['tp']:
                pnl = (position['tp'] - position['entry']) * position['size']
                exit = True
                
            if exit:
                gross = pnl
                fees = (position['entry'] + position['tp']) * position['size'] * FEE # Approx fee
                net = gross - fees
                balance += net
                position = None
                
                # Check Game State
                if balance >= 1000.0:
                    wins += 1
                    print(f"🏆 Run Completed! $50 -> ${balance:.2f}")
                    balance = 50.0 # Reset for next run
                elif balance < 10.0:
                    busts += 1
                    # print(f"💀 Bust! Resetting...")
                    balance = 50.0 # Reset for next run

        # Check Entry
        if sig and not position:
             risk_amt = balance * RISK_PCT
             dist = abs(sig['price'] - sig['stop_loss'])
             if dist > 0:
                 size = risk_amt / dist
                 # Leverage Cap
                 max_val = balance * LEVERAGE
                 if (size * sig['price']) > max_val:
                     size = max_val / sig['price']
                 
                 position = {
                     'entry': sig['price'],
                     'stop': sig['stop_loss'],
                     'tp': sig['take_profit'],
                     'size': size
                 }

    print("\n===== MONTE CARLO PROXY RESULTS =====")
    print(f"Total $1000 Jackpots Hit: {wins}")
    print(f"Total $50 Busts: {busts}")
    
    total_attempts = wins + busts
    if total_attempts > 0:
        success_rate = wins / total_attempts
        print(f"Success Probability per Attempt: {success_rate:.2%}")
        print(f"Avg Lives Needed for 1 Success: {1/success_rate:.1f}")
    else:
        print("Not enough signals to conclude.")

if __name__ == "__main__":
    run_monte_carlo_v5()
