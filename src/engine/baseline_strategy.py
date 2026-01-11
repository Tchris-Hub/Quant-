import pandas as pd
from src.engine.strategy_layer import BaseStrategy

class BaselineStrategy(BaseStrategy):
    """
    A simple technical strategy to serve as a performance baseline.
    Rules:
    - Long (Buy): RSI < 30 (Oversold) AND Close > SMA_20
    - Close (Sell): RSI > 70 (Overbought) OR Close < SMA_20
    """
    def __init__(self, name="Baseline_RSI_SMA"):
        super().__init__(name)

    def generate_signal(self, df):
        if df.empty or len(df) < 20:
            return None

        latest = df.iloc[-1]
        
        rsi = latest.get('RSI')
        close = latest.get('close')
        sma_20 = latest.get('SMA_20')

        if pd.isna(rsi):
            return None

        # Long Entry: RSI Oversold
        if rsi < 35:
            return {
                'action': 'buy',
                'confidence': 1.0,
                'reason': f"RSI Oversold ({rsi:.2f})",
                'size_percent': 0.05,
                'stop_loss': close * 0.95,  # 5% SL
                'take_profit': close * 1.10  # 10% TP
            }

        # Exit Signal
        if rsi > 65:
            return {
                'action': 'sell',
                'confidence': 1.0,
                'reason': f"RSI Overbought ({rsi:.2f}) or Price < SMA_20",
                'size_percent': 1.0
            }

        return {'action': 'hold'}
