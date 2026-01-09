from src.engine.backtester import Backtester
from src.engine.strategy_layer import BaseStrategy, StrategyAggregator
import pandas as pd

class AggressiveRSI(BaseStrategy):
    """An aggressive strategy to force trades and test leverage."""
    def __init__(self):
        super().__init__("AggressiveRSI")

    def generate_signal(self, df):
        if len(df) < 5: return None
        
        current_rsi = df['RSI'].iloc[-1]
        current_price = df['close'].iloc[-1]
        
        # Aggressive Buy to test leverage (Lowering threshold to 60 to force trigger)
        if current_rsi < 60: 
            return {
                'action': 'buy',
                'confidence': 0.8,
                'leverage': 5.0,     # 5x Leverage
                'size_percent': 0.04, # 4% of equity (x5 = 20% exposure)
                'stop_loss': current_price * 0.90,  # Wide SL
                'take_profit': current_price * 1.20, # Wide TP
                'reason': 'Testing Buy with 5x Leverage'
            }
        # Aggressive Sell
        elif current_rsi > 55:
            return {
                'action': 'sell',
                'confidence': 0.8,
                'reason': 'Testing Exit'
            }
        return None

if __name__ == "__main__":
    # 1. Initialize Aggregator and Strategy
    aggregator = StrategyAggregator()
    aggregator.add_strategy(AggressiveRSI())
    
    # 2. Initialize Backtester
    bt = Backtester(
        symbol="BTC/USDT", 
        timeframe="1h", 
        initial_capital=10000.0,
        fee_pct=0.001,
        slippage_pct=0.0005
    )
    
    # 3. Define a wrapper function to use the aggregator
    def aggregated_strategy(df):
        return aggregator.aggregate_signals(df)
        
    print("\n--- RUNNING LEVERAGE & LIQUIDATION TEST ---")
    bt.run(test_strategy=aggregated_strategy)
