import pandas as pd
import yaml
import numpy as np
from strategy_v2 import TrendStrategy
from risk_kernel import RiskKernel

def load_config():
    with open("/root/trading-system/config.yaml", "r") as f:
        return yaml.safe_load(f)

def run_v2_backtest():
    # 1. Config & Setup
    config = load_config()
    strategy = TrendStrategy(config)
    risk = RiskKernel(config)
    
    print("--- Loaded V2 Config (Trend Follower H4) ---")
    print(yaml.dump(config, default_flow_style=False))
    
    # 2. Load & Resample Data (5m -> 4H)
    print("--- Loading & Resampling Data ---")
    df = pd.read_csv("/root/trading-system/btc_full.csv", parse_dates=["timestamp"])
    df.set_index("timestamp", inplace=True)
    
    # Resample to 4H Candles
    df_h4 = df.resample('4h').agg({
        'open': 'first',
        'high': 'max',
        'low': 'min',
        'close': 'last',
        'volume': 'sum'
    }).dropna()
    df_h4.reset_index(inplace=True)
    
    print(f"Resampled: {len(df_h4)} H4 candles (from {df_h4['timestamp'].min()} to {df_h4['timestamp'].max()})")
    
    # 3. Simulation Loop
    balance = 10000.0
    peak_balance = balance
    position = None # {entry, stop, size, max_price}
    trades = []
    
    for i, row in df_h4.iterrows():
        candle = {
            'timestamp': row['timestamp'],
            'open': row['open'],
            'high': row['high'],
            'low': row['low'],
            'close': row['close'],
            'volume': row['volume']
        }
        
        # --- A. Check Exit / Trailing ---
        if position:
            # Check Stop Loss Hit
            if candle['low'] <= position['stop_loss']:
                pnl = (position['stop_loss'] - position['entry_price']) * position['size']
                balance += pnl
                trades.append(pnl)
                position = None
                
            # Update Trailing Stop (Dynamic)
            elif position:
                # Calculate current R-multiple profit
                current_r = (candle['high'] - position['entry_price']) / (position['entry_price'] - position['initial_stop'])
                
                # If profitable enough, tighten stop
                if current_r >= config['strategy']['trailing_start']:
                    # Trail by N ATRs below High
                    new_stop = candle['high'] - (position['atr'] * config['strategy']['trailing_mult'])
                    # Only move stop UP
                    if new_stop > position['stop_loss']:
                        position['stop_loss'] = new_stop
        
        # --- B. Update Strategy ---
        signal = strategy.update(candle)
        
        # --- C. Check Entry ---
        if signal and not position:
            allowed, reason = risk.can_trade(balance, peak_balance)
            
            if allowed:
                # Calculate Size
                size = risk.calculate_position_size(
                    signal['price'], 
                    signal['stop_loss'], 
                    balance
                )
                
                if size > 0:
                    position = {
                        "entry_price": signal['price'],
                        "stop_loss": signal['stop_loss'],
                        "initial_stop": signal['stop_loss'], # For R calc
                        "atr": signal['atr'],
                        "size": size,
                        "timestamp": candle['timestamp']
                    }
        
        # Update Peak
        peak_balance = max(peak_balance, balance)

    # 4. Results
    print("\n===== V2 BACKTEST RESULTS (H4 SWING) =====")
    print(f"Final Balance: ${balance:,.2f}")
    print(f"Total Trades: {len(trades)}")
    
    if trades:
        wins = [t for t in trades if t > 0]
        losses = [t for t in trades if t <= 0]
        win_rate = len(wins) / len(trades)
        pf = sum(wins) / abs(sum(losses)) if losses else float('inf')
        dd = (peak_balance - balance) / peak_balance
        
        print(f"Win Rate: {win_rate:.2%}")
        print(f"Profit Factor: {pf:.2f}")
        print(f"Max Drawdown: {dd:.2%}")
    else:
        print("No trades generated.")

if __name__ == "__main__":
    run_v2_backtest()
