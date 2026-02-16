import pandas as pd
import numpy as np
import yaml
from strategy_v2 import TrendStrategy
from risk_kernel import RiskKernel

def load_config():
    with open("/root/trading-system/config.yaml", "r") as f:
        return yaml.safe_load(f)

def run_advanced_backtest():
    # 1. Setup
    config = load_config()
    
    # --- STRATEGY TWEAK FOR WIN RATE ---
    # We add a fixed Take Profit at 1.5R to secure wins early
    # This usually increases Win Rate at the cost of massive runners
    config['strategy']['use_fixed_tp'] = True
    config['strategy']['fixed_tp_r'] = 1.5 
    
    strategy = TrendStrategy(config)
    risk = RiskKernel(config)
    
    print("--- Loaded Config (Advanced Backtest) ---")
    print(f"Strategy: {config['strategy']['name']}")
    print(f"Win Rate Tweak: Fixed TP @ {config['strategy']['fixed_tp_r']}R")

    # 2. Data
    print("--- Loading & Resampling Data ---")
    df = pd.read_csv("/root/trading-system/btc_full.csv", parse_dates=["timestamp"])
    df.set_index("timestamp", inplace=True)
    df_h4 = df.resample('4h').agg({
        'open': 'first', 'high': 'max', 'low': 'min', 'close': 'last', 'volume': 'sum'
    }).dropna().reset_index()

    # 3. Simulation Constants
    INITIAL_BALANCE = 10000.0
    FEE_RATE = 0.0006 # 0.06% Taker fee (Conservative)
    SLIPPAGE = 0.0002 # 0.02% Slippage estimate
    
    balance = INITIAL_BALANCE
    equity_curve = [balance]
    trades = []
    position = None 
    
    # 4. Loop
    for i, row in df_h4.iterrows():
        candle = row.to_dict()
        
        # --- A. Equity Tracking (Mark-to-Market) ---
        current_equity = balance
        if position:
            # Unreadlized PnL
            if position['side'] == 'long':
                unrealized = (candle['close'] - position['entry_price']) * position['size']
            else:
                unrealized = (position['entry_price'] - candle['close']) * position['size']
            current_equity += unrealized
        
        equity_curve.append(current_equity)

        # --- B. Manage Position ---
        if position:
            exit_price = None
            exit_reason = None
            
            # LIQUIDITY HUNTING EXIT LOGIC (V2.2)
            # If we hit the liquidity pool (Major High), we take 50% profit or trail tight
            liq_target = position.get('liquidity_target', 0)
            
            if liq_target > 0 and candle['high'] >= liq_target:
                 # Hit the Juice! Tighten Stop immediately to candle Low
                 new_stop = candle['low']
                 if new_stop > position['stop_loss']:
                     position['stop_loss'] = new_stop
                     # exit_reason = "LIQUIDITY_SWEPT_TRAIL" (Wait for stop hit)

            # 1. Check Stop Loss
            if candle['low'] <= position['stop_loss']:
                exit_price = position['stop_loss']
                exit_reason = "STOP_LOSS"
            
            # 2. Check Fixed Take Profit (Win Rate Booster)
            elif config['strategy'].get('use_fixed_tp') and candle['high'] >= position['take_profit']:
                exit_price = position['take_profit']
                exit_reason = "TAKE_PROFIT_FIXED"
                
            # 3. Trailing Stop (Dynamic)
            elif position:
                # Update Trailing
                current_r = (candle['high'] - position['entry_price']) / (position['entry_price'] - position['initial_stop'])
                if current_r >= config['strategy']['trailing_start']:
                     new_stop = candle['high'] - (position['atr'] * config['strategy']['trailing_mult'])
                     if new_stop > position['stop_loss']:
                         position['stop_loss'] = new_stop
                         # If trailing stop is hit in same candle (whipsaw), we take the stop
                         if candle['low'] <= new_stop:
                             exit_price = new_stop
                             exit_reason = "TRAILING_STOP"

            # Execute Exit
            if exit_price:
                # Calculate PnL with Fees
                gross_pnl = (exit_price - position['entry_price']) * position['size']
                entry_fee = (position['entry_price'] * position['size']) * FEE_RATE
                exit_fee = (exit_price * position['size']) * FEE_RATE
                net_pnl = gross_pnl - entry_fee - exit_fee
                
                balance += net_pnl
                trades.append({
                    'entry_date': position['timestamp'],
                    'exit_date': candle['timestamp'],
                    'reason': exit_reason,
                    'pnl_net': net_pnl,
                    'pnl_pct': (net_pnl / INITIAL_BALANCE) * 100,
                    'balance': balance
                })
                position = None

        # --- C. Entry Logic ---
        signal = strategy.update(candle)
        
        if signal and not position:
            allowed, reason = risk.can_trade(balance, max(equity_curve))
            if allowed:
                size = risk.calculate_position_size(signal['price'], signal['stop_loss'], balance)
                
                # Apply Fixed TP for Win Rate
                risk_dist = abs(signal['price'] - signal['stop_loss'])
                tp_price = signal['price'] + (risk_dist * config['strategy']['fixed_tp_r'])
                
                if size > 0:
                    # Fee deduction from balance (simulated)
                    entry_fee = (signal['price'] * size) * FEE_RATE
                    balance -= entry_fee 
                    
                    position = {
                        "side": "long",
                        "entry_price": signal['price'],
                        "stop_loss": signal['stop_loss'],
                        "take_profit": tp_price,
                        "initial_stop": signal['stop_loss'],
                        "atr": signal['atr'],
                        "size": size,
                        "timestamp": candle['timestamp']
                    }

    # 5. Advanced Metrics
    equity_series = pd.Series(equity_curve)
    peak = equity_series.cummax()
    drawdown = (equity_series - peak) / peak
    max_dd = drawdown.min()
    
    print("\n===== ADVANCED BACKTEST RESULTS (V3) =====")
    print(f"Final Balance: ${balance:,.2f}")
    print(f"Total Trades: {len(trades)}")
    
    if trades:
        wins = [t for t in trades if t['pnl_net'] > 0]
        losses = [t for t in trades if t['pnl_net'] <= 0]
        win_rate = len(wins) / len(trades)
        
        gross_win = sum(t['pnl_net'] for t in wins)
        gross_loss = abs(sum(t['pnl_net'] for t in losses)) if losses else 0
        pf = gross_win / gross_loss if gross_loss > 0 else float('inf')
        
        print(f"Win Rate: {win_rate:.2%} (Target: >50%)")
        print(f"Profit Factor: {pf:.2f}")
        print(f"Max Drawdown (Real): {max_dd:.2%}")
        
        # Streak Analysis
        print(f"Avg Win: ${np.mean([t['pnl_net'] for t in wins]):.2f}")
        print(f"Avg Loss: ${np.mean([t['pnl_net'] for t in losses]) if losses else 0:.2f}")

if __name__ == "__main__":
    run_advanced_backtest()
