import csv
import os
from datetime import datetime
import pandas as pd

class TradeLogger:
    def __init__(self, data_dir="data"):
        self.data_dir = data_dir
        self.trades_file = os.path.join(self.data_dir, "trades.csv")
        self._ensure_file_exists()

    def _ensure_file_exists(self):
        """Create trades CSV if it doesn't exist."""
        if not os.path.exists(self.data_dir):
            os.makedirs(self.data_dir)
            
        if not os.path.exists(self.trades_file):
            with open(self.trades_file, 'w', newline='') as f:
                writer = csv.writer(f)
                writer.writerow([
                    'timestamp', 'symbol', 'action', 'price', 'amount', 
                    'cost', 'fee', 'pnl', 'pnl_percent', 'reason', 'strategy'
                ])

    def log_trade(self, trade_data):
        """
        Log a completed trade.
        
        trade_data: dict containing:
            - symbol
            - action (buy/sell)
            - price
            - amount
            - cost (price * amount)
            - fee
            - pnl (optional, for closing trades)
            - pnl_percent (optional)
            - reason
            - strategy (optional)
        """
        try:
            with open(self.trades_file, 'a', newline='') as f:
                writer = csv.writer(f)
                writer.writerow([
                    trade_data.get('timestamp', datetime.now().isoformat()),
                    trade_data.get('symbol'),
                    trade_data.get('action'),
                    trade_data.get('price'),
                    trade_data.get('amount'),
                    trade_data.get('cost'),
                    trade_data.get('fee', 0),
                    trade_data.get('pnl', 0),
                    trade_data.get('pnl_percent', 0),
                    trade_data.get('reason', ''),
                    trade_data.get('strategy', 'DeepSeek-V1')
                ])
            print(f"[Logger] Trade saved to {self.trades_file}")
        except Exception as e:
            print(f"[Logger] Error saving trade: {e}")

    def get_trade_history(self):
        """Load trade history as DataFrame."""
        if os.path.exists(self.trades_file):
            return pd.read_csv(self.trades_file)
        return pd.DataFrame()

    def get_stats(self):
        """Calculate basic performance stats."""
        df = self.get_trade_history()
        if df.empty:
            return {"total_trades": 0, "win_rate": 0, "total_pnl": 0}
            
        closed_trades = df[df['action'] == 'sell'] # Assuming sell closes position
        if closed_trades.empty:
            return {"total_trades": len(df), "win_rate": 0, "total_pnl": 0}
            
        wins = len(closed_trades[closed_trades['pnl'] > 0])
        total_pnl = closed_trades['pnl'].sum()
        
        return {
            "total_trades": len(closed_trades),
            "win_rate": (wins / len(closed_trades)) * 100,
            "total_pnl": total_pnl
        }
