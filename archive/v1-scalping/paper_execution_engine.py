class PaperExecutionEngine:
    def __init__(self, initial_balance=10000, fee_rate=0.00055, slippage=0.0001):
        self.initial_balance = initial_balance
        self.balance = initial_balance
        self.equity = initial_balance
        self.open_position = None
        self.trade_history = []
        self.equity_curve = [initial_balance]
        self.peak_equity = initial_balance
        self.max_drawdown = 0

        self.fee_rate = fee_rate
        self.slippage = slippage

    def get_balance(self):
        return {
            "balance": self.balance,
            "equity": self.equity
        }

    def place_market_order(self, side, entry_price, stop_price, size):
        if self.open_position:
            return None

        # Apply slippage on entry
        if side == "long":
            entry_price *= (1 + self.slippage)
        else:
            entry_price *= (1 - self.slippage)

        notional = entry_price * size
        entry_fee = notional * self.fee_rate

        self.balance -= entry_fee

        self.open_position = {
            "side": side,
            "entry": entry_price,
            "stop": stop_price,
            "size": size
        }

        return self.open_position

    def close_position(self, exit_price):
        if not self.open_position:
            return None

        position = self.open_position

        # Apply slippage on exit
        if position["side"] == "long":
            exit_price *= (1 - self.slippage)
            pnl = (exit_price - position["entry"]) * position["size"]
        else:
            exit_price *= (1 + self.slippage)
            pnl = (position["entry"] - exit_price) * position["size"]

        notional = exit_price * position["size"]
        exit_fee = notional * self.fee_rate

        pnl -= exit_fee

        self.balance += pnl
        self.equity = self.balance

        self.trade_history.append({
            "entry": position["entry"],
            "exit": exit_price,
            "pnl": pnl
        })

        self.equity_curve.append(self.equity)

        self.peak_equity = max(self.peak_equity, self.equity)
        drawdown = (self.peak_equity - self.equity) / self.peak_equity
        self.max_drawdown = max(self.max_drawdown, drawdown)

        self.open_position = None

        return pnl

    def performance_summary(self):
        wins = [t for t in self.trade_history if t["pnl"] > 0]
        losses = [t for t in self.trade_history if t["pnl"] <= 0]

        total_trades = len(self.trade_history)
        total_pnl = sum(t["pnl"] for t in self.trade_history)

        win_rate = len(wins) / total_trades if total_trades > 0 else 0
        avg_win = sum(t["pnl"] for t in wins) / len(wins) if wins else 0
        avg_loss = sum(t["pnl"] for t in losses) / len(losses) if losses else 0

        gross_profit = sum(t["pnl"] for t in wins)
        gross_loss = abs(sum(t["pnl"] for t in losses))

        profit_factor = gross_profit / gross_loss if gross_loss != 0 else 0

        expectancy = (
            (win_rate * avg_win) + ((1 - win_rate) * avg_loss)
            if total_trades > 0 else 0
        )

        return {
            "initial_balance": self.initial_balance,
            "final_balance": self.balance,
            "total_trades": total_trades,
            "total_pnl": total_pnl,
            "win_rate": win_rate,
            "avg_win": avg_win,
            "avg_loss": avg_loss,
            "profit_factor": profit_factor,
            "expectancy": expectancy,
            "max_drawdown": self.max_drawdown
        }
