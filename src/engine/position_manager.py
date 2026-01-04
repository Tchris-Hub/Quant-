import json
import os
from datetime import datetime

class PositionManager:
    def __init__(self, data_dir="data"):
        self.data_dir = data_dir
        self.positions_file = os.path.join(self.data_dir, "open_positions.json")
        self.positions = self._load_positions()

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

    def open_position(self, symbol, price, amount, stop_loss, take_profit, reason=""):
        """Record a new open position."""
        if symbol in self.positions:
            print(f"[PositionManager] Warning: Position already exists for {symbol}")
            return False

        self.positions[symbol] = {
            "entry_price": price,
            "amount": amount,
            "cost": price * amount,
            "stop_loss": stop_loss,
            "take_profit": take_profit,
            "entry_time": datetime.now().isoformat(),
            "reason": reason,
            "highest_price": price # For trailing stop logic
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

    def check_exit_conditions(self, symbol, current_price):
        """
        Check if Stop Loss or Take Profit is hit.
        Returns: (should_exit, reason)
        """
        position = self.positions.get(symbol)
        if not position:
            return False, None

        stop_loss = position.get('stop_loss')
        take_profit = position.get('take_profit')

        # Update highest price for potential trailing stop logic
        if current_price > position.get('highest_price', 0):
            self.update_position(symbol, {'highest_price': current_price})

        # Check Stop Loss
        if stop_loss and current_price <= stop_loss:
            return True, "STOP_LOSS_HIT"

        # Check Take Profit
        if take_profit and current_price >= take_profit:
            return True, "TAKE_PROFIT_HIT"

        return False, None
