import pandas as pd
import numpy as np
import yaml
from strategy_v4 import MoonshotStrategy

def load_config():
    with open("/root/trading-system/config.yaml", "r") as f:
        return yaml.safe_load(f)

def run_moonshot_sim():
    # 1. Config & Setup
    config = load_config()
    strategy = MoonshotStrategy(config)
    
    print("--- Loaded V4 Config (Moonshot H1) ---")
    print(yaml.dump(config, default_flow_style=False))
    
    # 2. Load & Resample Data (5m -> 1H)
    print("--- Loading & Resampling Data ---")
    df = pd.read_csv("/root/trading-system/btc_full.csv", parse_dates=["timestamp"])
    df.set_index("timestamp", inplace=True)
    df_h1 = df.resample('1h').agg({
        'open': 'first', 'high': 'max', 'low': 'min', 'close': 'last', 'volume': 'sum'
    }).dropna().reset_index()
    
    print(f"Resampled: {len(df_h1)} H1 candles (from {df_h1['timestamp'].min()} to {df_h1['timestamp'].max()})")
    
    # 3. Aggressive Compounding Sim
    balance = 50.0  # Starting Small ($50)
    peak_balance = balance
    trades = []
    position = None 
    
    RISK_PCT = config['risk']['risk_per_trade'] # 5% per trade
    LEVERAGE = config['risk']['max_leverage']   # 10x
    FEE = 0.0006 # Future Fees
    
    for i, row in df_h1.iterrows():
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
                    'entry': position['timestamp'],
                    'exit': candle['timestamp'],
                    'reason': exit_reason,
                    'pnl': net_pnl,
                    'roi': (net_pnl / position['initial_margin']) * 100,
                    'balance': balance
                })
                position = None
                
                # BUST CHECK
                if balance < 10: 
                    print("⚠️ ACCOUNT BLOWN (<$10) ⚠️")
                    break

        # --- B. Update Strategy ---
        signal = strategy.update(candle)
        
        # --- C. Check Entry (Compounding) ---
        if signal and not position:
            # Risk Sizing: Risk 5% of CURRENT balance
            risk_amt = balance * RISK_PCT
            dist = abs(signal['price'] - signal['stop_loss'])
            
            if dist > 0:
                # Raw Size = Risk / Distance
                raw_size = risk_amt / dist
                
                # Cap Size by Leverage (Max Position Value = Balance * 10x)
                max_pos_value = balance * LEVERAGE
                pos_value = raw_size * signal['price']
                
                if pos_value > max_pos_value:
                    raw_size = max_pos_value / signal['price'] # Cap to max leverage
                
                initial_margin = (raw_size * signal['price']) / LEVERAGE
                
                # Check if we have enough margin
                if initial_margin < balance:
                    position = {
                        "side": "long",
                        "entry_price": signal['price'],
                        "stop_loss": signal['stop_loss'],
                        "take_profit": signal['take_profit'],
                        "size": raw_size,
                        "initial_margin": initial_margin,
                        "timestamp": candle['timestamp']
                    }
        
        peak_balance = max(peak_balance, balance)

    # 4. Results
    print("\n===== V4 MOONSHOT RESULTS ($50 -> ???) =====")
    print(f"Final Balance: ${balance:,.2f}")
    print(f"Total Trades: {len(trades)}")
    
    if trades:
        wins = [t for t in trades if t['pnl'] > 0]
        win_rate = len(wins) / len(trades)
        roi_avg = np.mean([t['roi'] for t in trades])
        
        print(f"Win Rate: {win_rate:.2%}")
        print(f"Avg ROI per Trade: {roi_avg:.2f}%")
        print(f"Max Drawdown: {(peak_balance - balance) / peak_balance:.2%}")
        
        # Growth Multiplier
        multiplier = balance / 50.0
        print(f"GROWTH FACTOR: {multiplier:.2f}x")

if __name__ == "__main__":
    run_moonshot_sim()
