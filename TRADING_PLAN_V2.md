# Trading Plan: V2 - Structural Trend Follower (H4)

## 1. Philosophy
- **Market:** Bitcoin (BTC)
- **Timeframe:** 4 Hours (H4) - Reduces noise, captures major moves.
- **Style:** Trend Following (Swing)
- **Edge:** Capture 70% of the trend meat, avoid choppy sideways.

## 2. Risk Management (The Holy Grail)
- **Risk Per Trade:** 1.0% (Increased from 0.5% due to higher win rate expected in H4)
- **Max Drawdown:** 20% (Hard Stop)
- **Leverage:** 2x (Conservative)

## 3. Entry Logic (The Signal)
1. **Trend Filter:** Price > EMA 200 (Long Only for Bull Market)
2. **Momentum:** MACD Histogram > 0 and Rising.
3. **Structure:** Price closes above the High of the last 10 candles (Local Breakout).

## 4. Exit Logic (The Profit)
- **Initial Stop Loss:** Recent Low (Swing Low) or 2x ATR.
- **Trailing Stop:** Activate when +1R profit. Trail by Swing Lows or Chandelier Exit (3x ATR).
- **Take Profit:** Open (Let winners run).

## 5. Execution
- **Order Type:** Stop Market (Buy Stop) at Breakout Level.
- **Frequency:** ~2-5 trades per week.
