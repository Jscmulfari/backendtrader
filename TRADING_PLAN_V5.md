# Trading Plan: V5 - SMC Scalper (M15)

## 1. Philosophy
- **Objective:** High Risk/Reward Ratio Scalping ($50 -> $1,000).
- **Style:** Smart Money Concepts (SMC).
- **Timeframe:** 15 Minutes (M15) - Best balance for structure & precision.
- **Edge:** Exploiting market inefficiencies (Fair Value Gaps) within trend.

## 2. Risk Management
- **Risk Per Trade:** Fixed $5 (10% of initial $50). 
- **Leverage:** 25x (High but calculated).
- **Max Drawdown:** N/A (We have 20 "lives" of $50).
- **R:R Target:** Minimum 1:3.

## 3. Entry Logic (The Setup)
1. **Trend Filter:** Price > EMA 50 (Uptrend) or < EMA 50 (Downtrend).
2. **FVG Detection:**
   - Bullish FVG: Candle 1 High < Candle 3 Low (Gap in middle).
   - Bearish FVG: Candle 1 Low > Candle 3 High.
3. **Execution:** Limit Order at the FVG start (Discount).

## 4. Exit Logic
- **Stop Loss:** Just beyond the Candle 1 (Invalidation Point).
- **Take Profit:** Fixed 3R (3x Risk) or Structure Liquidity.

## 5. Execution
- **Order Type:** Limit (Maker).
- **Frequency:** Medium (~2-4 setups/day).
