class RiskKernel:
    def __init__(self, config):
        self.max_drawdown = config['risk']['max_drawdown']
        self.risk_per_trade = config['risk']['risk_per_trade']
        self.max_leverage = config['risk']['max_leverage']
        self.daily_loss_limit = config['risk'].get('daily_loss_limit', 0.05)

    def can_trade(self, current_equity, peak_equity, daily_pnl_pct=0):
        """
        Check if trading is allowed based on risk parameters.
        Returns: (bool, str_reason)
        """
        # 1. Check Max Drawdown
        if peak_equity > 0:
            drawdown = (peak_equity - current_equity) / peak_equity
            if drawdown >= self.max_drawdown:
                return False, f"MAX DRAWDOWN HIT: {drawdown:.2%} >= {self.max_drawdown:.2%}"

        # 2. Check Daily Loss Limit
        if daily_pnl_pct <= -self.daily_loss_limit:
            return False, f"DAILY LOSS LIMIT HIT: {daily_pnl_pct:.2%} <= -{self.daily_loss_limit:.2%}"

        return True, "OK"

    def calculate_position_size(self, entry_price, stop_price, equity):
        """
        Calculate position size based on risk per trade and leverage limits.
        """
        if entry_price <= 0 or stop_price <= 0:
            return 0.0

        risk_amount = equity * self.risk_per_trade
        stop_distance = abs(entry_price - stop_price)

        if stop_distance == 0:
            return 0.0

        # Raw size based on risk
        position_size = risk_amount / stop_distance
        
        # Check Leverage Constraint
        max_position_value = equity * self.max_leverage
        position_value = position_size * entry_price
        
        if position_value > max_position_value:
            # Cap size to max leverage
            position_size = max_position_value / entry_price

        return position_size
