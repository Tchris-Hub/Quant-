import pandas as pd
from abc import ABC, abstractmethod

class BaseStrategy(ABC):
    """
    Abstract base class for all trading strategies.
    Every strategy must implement generate_signal.
    """
    def __init__(self, name):
        self.name = name

    @abstractmethod
    def generate_signal(self, df):
        """
        Returns a signal dictionary or None.
        Signal: {
            'action': 'buy' | 'sell' | 'hold',
            'confidence': float,
            'reason': str,
            'stop_loss': float (optional),
            'take_profit': float (optional)
        }
        """
        pass

class StrategyAggregator:
    """
    Combines signals from multiple strategies.
    Currently implements a simple weighted voting system.
    """
    def __init__(self, strategies=None):
        self.strategies = strategies or []
        
    def add_strategy(self, strategy):
        self.strategies.append(strategy)

    def aggregate_signals(self, df):
        """
        Polls all strategies and returns a single unified signal.
        """
        signals = []
        for strategy in self.strategies:
            signal = strategy.generate_signal(df)
            if signal:
                signal['strategy_name'] = strategy.name
                signals.append(signal)

        if not signals:
            return None

        # Simple Consensus Logic:
        # 1. Count votes for Buy vs Sell
        buy_votes = [s for s in signals if s['action'] == 'buy']
        sell_votes = [s for s in signals if s['action'] == 'sell']
        
        # 2. If conflict (Buy and Sell both proposed), stay neutral (HOLD)
        if buy_votes and sell_votes:
            return {
                'action': 'hold',
                'confidence': 1.0,
                'reason': f"Conflict between {len(buy_votes)} Buy and {len(sell_votes)} Sell signals."
            }
        
        # 3. If consensus, pick the highest confidence one
        if buy_votes:
            best_buy = max(buy_votes, key=lambda x: x['confidence'])
            return best_buy
            
        if sell_votes:
            best_sell = max(sell_votes, key=lambda x: x['confidence'])
            return best_sell

        return {
            'action': 'hold',
            'confidence': 1.0,
            'reason': "All strategies returned HOLD or no signals."
        }
