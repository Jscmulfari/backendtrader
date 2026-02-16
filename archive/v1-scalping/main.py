import pandas as pd
import yaml
from strategy import CompressionBreakoutStrategy
from risk_kernel import RiskKernel

def load_config():
    with open("/root/trading-system/config.yaml", "r") as f:
        return yaml.safe_load(f)

def backtest():
    # 1. Load Config
    config = load_config()
    print("--- Loaded Config ---")
    print(yaml.dump(config, default_flow_style=False))
    
    # 2. Initialize Components
    strategy = CompressionBreakoutStrategy(config)
    risk_kernel = RiskKernel(config)
    
    # 3. Load Data
    print("--- Loading Data ---")
    df = pd.read_csv("/root/trading-system/btc_full.csv", parse_dates=["timestamp"])
    df.sort_values("timestamp", inplace=True)
    df.reset_index(drop=True, inplace=True)
    print(f"Data loaded: {len(df)} candles")

    # 4. Simulation Variables
    equity = 10000.0
    peak_equity = equity
    position = None
    trades = []
    daily_pnl = 0.0 # Simplified daily tracking (resets not implemented for full continuous sim)

    # 5. Run Loop
    print("--- Starting Backtest ---")
    for i, row in df.iterrows():
        if i % 1000 == 0:
            print(f"Processing candle {i}/{len(df)}")
        candle = {
            "timestamp": row["timestamp"],
            "open": row["open"],
            "high": row["high"],
            "low": row["low"],
            "close": row["close"],
            "volume": row.get("volume", 0)
        }

        # --- A. Check Open Position ---
        if position:
            pnl = 0
            exit_reason = ""
            
            if position['side'] == 'long':
                if candle['low'] <= position['stop_loss']:
                    pnl = (position['stop_loss'] - position['entry_price']) * position['size']
                    exit_reason = "STOP_LOSS"
                elif candle['high'] >= position['take_profit']:
                    pnl = (position['take_profit'] - position['entry_price']) * position['size']
                    exit_reason = "TAKE_PROFIT"
            
            elif position['side'] == 'short':
                if candle['high'] >= position['stop_loss']:
                    pnl = (position['entry_price'] - position['stop_loss']) * position['size']
                    exit_reason = "STOP_LOSS"
                elif candle['low'] <= position['take_profit']:
                    pnl = (position['entry_price'] - position['take_profit']) * position['size']
                    exit_reason = "TAKE_PROFIT"

            if exit_reason:
                equity += pnl
                trades.append({
                    "entry_time": position['entry_time'],
                    "exit_time": candle['timestamp'],
                    "side": position['side'],
                    "pnl": pnl,
                    "reason": exit_reason,
                    "equity": equity
                })
                position = None
                
                # Check Risk State (Kill Switch)
                allowed, reason = risk_kernel.can_trade(equity, peak_equity)
                if not allowed:
                    print(f"RISK HALT at {candle['timestamp']}: {reason}")
                    break

        # Update Peak Equity
        peak_equity = max(peak_equity, equity)

        # --- B. Update Strategy ---
        signal = strategy.update(candle)

        # --- C. Check for New Entry ---
        if signal and not position:
            allowed, reason = risk_kernel.can_trade(equity, peak_equity)
            
            if allowed:
                # Calculate Size
                size = risk_kernel.calculate_position_size(
                    signal['price'], 
                    signal['stop_loss'], 
                    equity
                )
                
                if size > 0:
                    position = {
                        "entry_time": candle['timestamp'],
                        "side": signal['signal'],
                        "entry_price": signal['price'],
                        "stop_loss": signal['stop_loss'],
                        "take_profit": signal['take_profit'],
                        "size": size
                    }

    # 6. Report
    print("\n===== BACKTEST RESULTS =====")
    print(f"Final Equity: {equity:.2f}")
    print(f"Total Trades: {len(trades)}")
    
    wins = [t for t in trades if t['pnl'] > 0]
    losses = [t for t in trades if t['pnl'] <= 0]
    
    win_rate = len(wins) / len(trades) if trades else 0
    avg_win = sum(t['pnl'] for t in wins) / len(wins) if wins else 0
    avg_loss = sum(t['pnl'] for t in losses) / len(losses) if losses else 0
    profit_factor = abs(sum(t['pnl'] for t in wins) / sum(t['pnl'] for t in losses)) if losses and sum(t['pnl'] for t in losses) != 0 else 0
    
    print(f"Win Rate: {win_rate:.2%}")
    print(f"Profit Factor: {profit_factor:.2f}")
    print(f"Max Drawdown: {(peak_equity - equity) / peak_equity:.2%}")

if __name__ == "__main__":
    backtest()
