import json
import os
from datetime import datetime

class PositionManager:
    def __init__(self, data_dir="data"):
        self.data_dir = data_dir
        self.positions_file = os.path.join(self.data_dir, "open_positions.json")
        self.positions = self._load_positions()
        
        # Funding Stats
        self.last_funding_time = None
        self.base_funding_rate = 0.0001 # 0.01% per 8h

    def _load_positions(self):
        """Load open positions from JSON."""
        if os.path.exists(self.positions_file):
            try:
                with open(self.positions_file, 'r') as f:
                    return json.load(f)
            except json.JSONDecodeError:
                return {}
        return {}

    def _save_positions(self):
        """Save open positions to JSON."""
        try:
            with open(self.positions_file, 'w') as f:
                json.dump(self.positions, f, indent=2)
        except Exception as e:
            print(f"[PositionManager] Error saving positions: {e}")

    def open_position(self, symbol, price, amount, leverage=1, margin=0, stop_loss=None, take_profit=None, reason="", strategy="default"):
        """Record a new open position."""
        if symbol in self.positions:
            print(f"[PositionManager] Warning: Position already exists for {symbol}")
            return False

        liquidation_price = self.calculate_liquidation_price(price, leverage, "long")

        self.positions[symbol] = {
            "entry_price": price,
            "amount": amount,
            "leverage": leverage,
            "margin": margin,
            "liquidation_price": liquidation_price,
            "stop_loss": stop_loss,
            "take_profit": take_profit,
            "entry_time": datetime.now().isoformat(),
            "reason": reason,
            "strategy": strategy,
            "highest_price": price
        }
        self._save_positions()
        print(f"[PositionManager] Position opened for {symbol}")
        return True

    def close_position(self, symbol):
        """Remove a position (after it's been sold)."""
        if symbol in self.positions:
            position = self.positions.pop(symbol)
            self._save_positions()
            print(f"[PositionManager] Position closed for {symbol}")
            return position
        return None

    def get_position(self, symbol):
        """Get details of an active position."""
        return self.positions.get(symbol)

    def update_position(self, symbol, updates):
        """Update position details (e.g. trailing stop)."""
        if symbol in self.positions:
            self.positions[symbol].update(updates)
            self._save_positions()
            return True
        return False

    def check_exit_conditions(self, symbol, current_price, mark_price=None):
        """
        Check if Stop Loss, Take Profit, or Liquidation is hit.
        Liquidation is ALWAYS checked against Mark Price.
        """
        position = self.positions.get(symbol)
        if not position:
            return False, None

        # If no mark_price provided, fallback to current_price (last trade)
        ref_price = mark_price if mark_price else current_price
        
        stop_loss = position.get('stop_loss')
        take_profit = position.get('take_profit')
        liq_price = position.get('liquidation_price')

        # Update highest price for potential trailing stop logic
        if current_price > position.get('highest_price', 0):
            self.update_position(symbol, {'highest_price': current_price})

        # Check Liquidation (Highest Priority - Checked against Mark Price)
        if liq_price and ref_price <= liq_price:
            return True, "LIQUIDATION_HIT"

        # Check Stop Loss
        if stop_loss and current_price <= stop_loss:
            return True, "STOP_LOSS_HIT"

        # Check Take Profit
        if take_profit and current_price >= take_profit:
            return True, "TAKE_PROFIT_HIT"

        return False, None

    def calculate_liquidation_price(self, entry_price, leverage, side="long"):
        """
        Simplified liquidation formula for demonstration.
        Liq Price = Entry * (1 - 1/Leverage + MaintenanceMargin)
        """
        maintenance_margin = 0.01 # 1% maintenance margin
        if side == "long":
            return entry_price * (1 - (1 / leverage) + maintenance_margin)
        else: # short
            return entry_price * (1 + (1 / leverage) - maintenance_margin)

    def get_mark_price(self, last_price, volatility_index=1.0):
        """
        Simulate Mark Price as a smoothed version of Last Price with some noise.
        Mark Price = Last Price * (1 + stochastic_offset)
        """
        import random
        # Stochastic offset centered around 0, increases with volatility
        offset = random.gauss(0, 0.001 * volatility_index) 
        return last_price * (1 + offset)

    def apply_funding_fees(self, symbol, mark_price, volatility_index=1.0):
        """
        Model stochastic funding rates that spike in volatile markets.
        Funding = PositionValue * Rate
        Returns: fee_amount
        """
        position = self.positions.get(symbol)
        if not position: return 0
        
        # Stochastic Rate: Spikes if volatility is high
        import random
        spike = max(0, random.gauss(0, 0.0005 * volatility_index))
        actual_rate = self.base_funding_rate + spike
        
        # Long pays Short if rate is positive (typical bull market)
        position_value = position['amount'] * mark_price
        funding_fee = position_value * actual_rate
        
        # Update margin (reduction due to fee)
        new_margin = position['margin'] - funding_fee
        self.update_position(symbol, {'margin': new_margin})
        
        print(f"[Funding] Applied fee of ${funding_fee:.4f} to {symbol} (Rate: {actual_rate*100:.4f}%)")
        return funding_fee
