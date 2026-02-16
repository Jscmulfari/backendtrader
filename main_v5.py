import pandas as pd
import numpy as np
import yaml
from strategy_v5 import SMC_Scalper

def load_config():
    with open("/root/trading-system/config.yaml", "r") as f:
        return yaml.safe_load(f)

def run_scalp_v5():
    # 1. Config & Setup
    config = load_config()
    strategy = SMC_Scalper(config)
    
    print("--- Loaded V5 Config (SMC Scalp M15) ---")
    print(yaml.dump(config, default_flow_style=False))
    
    # 2. Load & Resample Data (5m -> 15m)
    print("--- Loading & Resampling Data ---")
    df = pd.read_csv("/root/trading-system/btc_full.csv", parse_dates=["timestamp"])
    df.set_index("timestamp", inplace=True)
    df_m15 = df.resample('15min').agg({
        'open': 'first', 'high': 'max', 'low': 'min', 'close': 'last', 'volume': 'sum'
    }).dropna().reset_index()
    
    print(f"Resampled: {len(df_m15)} M15 candles (from {df_m15['timestamp'].min()} to {df_m15['timestamp'].max()})")
    
    # 3. Aggressive Compounding Sim (Lives System)
    START_LIVES = 10  # 10 intents of $50
    CAPITAL_PER_LIFE = 50.0
    TARGET = 1000.0
    
    current_life = 1
    balance = CAPITAL_PER_LIFE
    peak_balance = balance
    trades = []
    position = None 
    
    RISK_PCT = config['risk']['risk_per_trade'] # 10% per trade (Dynamic)
    LEVERAGE = config['risk']['max_leverage']   # 25x
    FEE = 0.0006 
    
    for i, row in df_m15.iterrows():
        candle = row.to_dict()
        
        # --- A. Check Exit ---
        if position:
            pnl = 0
            exit_reason = None
            
            # Stop Loss (Liquidation Check)
            if candle['low'] <= position['stop_loss']:
                pnl = (position['stop_loss'] - position['entry_price']) * position['size']
                exit_reason = "STOP_LOSS"
            
            # Take Profit (Explosion)
            elif candle['high'] >= position['take_profit']:
                pnl = (position['take_profit'] - position['entry_price']) * position['size']
                exit_reason = "TAKE_PROFIT"
                
            # Execute Exit
            if exit_reason:
                # Calculate PnL with Fees & Leverage impact
                gross_pnl = pnl
                fees = (position['entry_price'] * position['size'] * FEE) + (candle['close'] * position['size'] * FEE)
                net_pnl = gross_pnl - fees
                
                balance += net_pnl
                trades.append({
                    'life': current_life,
                    'entry': position['timestamp'],
                    'exit': candle['timestamp'],
                    'reason': exit_reason,
                    'pnl': net_pnl,
                    'balance': balance
                })
                position = None
                
                # BUST CHECK
                if balance < 10: 
                    print(f"💀 LIFE {current_life} LOST (Balance < $10)")
                    current_life += 1
                    balance = CAPITAL_PER_LIFE # Reset
                    if current_life > START_LIVES:
                        print("🚫 ALL LIVES LOST. GAME OVER.")
                        break
                
                # TARGET CHECK
                if balance >= TARGET:
                    print(f"🎉 VICTORY! REACHED ${balance:.2f} ON LIFE {current_life} 🎉")
                    break

        if current_life > START_LIVES: break

        # --- B. Update Strategy ---
        signal = strategy.update(candle)
        
        # --- C. Check Entry (Compounding) ---
        if signal and not position:
            # Risk Sizing: Risk 10% of CURRENT balance
            risk_amt = balance * RISK_PCT
            dist = abs(signal['price'] - signal['stop_loss'])
            
            if dist > 0:
                # Raw Size = Risk / Distance
                raw_size = risk_amt / dist
                
                # Cap Size by Leverage
                max_pos_value = balance * LEVERAGE
                pos_value = raw_size * signal['price']
                
                if pos_value > max_pos_value:
                    raw_size = max_pos_value / signal['price'] 
                
                initial_margin = (raw_size * signal['price']) / LEVERAGE
                
                if initial_margin < balance:
                    position = {
                        "side": "long",
                        "entry_price": signal['price'],
                        "stop_loss": signal['stop_loss'],
                        "take_profit": signal['take_profit'],
                        "size": raw_size,
                        "timestamp": candle['timestamp']
                    }
        
        peak_balance = max(peak_balance, balance)

    # 4. Results
    print("\n===== V5 SMC SCALP RESULTS =====")
    print(f"Final Outcome: Life {current_life}/{START_LIVES}")
    print(f"Final Balance: ${balance:,.2f}")
    
    if trades:
        wins = [t for t in trades if t['pnl'] > 0]
        win_rate = len(wins) / len(trades)
        print(f"Win Rate: {win_rate:.2%}")
        print(f"Total Trades: {len(trades)}")

if __name__ == "__main__":
    run_scalp_v5()
