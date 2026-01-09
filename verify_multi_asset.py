import shutil
import os
import pandas as pd
from src.engine.backtester import Backtester

def verify_multi_asset():
    print("--- 1. Setting up Mock Data ---")
    if not os.path.exists("data"):
        os.makedirs("data")

    # Mock ETH data by copying BTC data (if exists)
    if os.path.exists("data/BTC_USDT_1h.csv"):
        shutil.copy("data/BTC_USDT_1h.csv", "data/ETH_USDT_1h.csv")
        print("Created mock ETH_USDT_1h.csv from BTC data.")
    else:
        print("Error: BTC data not found. Cannot mock ETH.")
        return

    print("\n--- 2. Initializing Multi-Asset Backtester ---")
    symbols = ["BTC/USDT", "ETH/USDT"]
    bt = Backtester(symbols, "1h")

    print("\n--- 3. Running Simulation with Correlation Check ---")
    
    # Simple Strategy that tries to buy ALL symbols at once
    def aggressive_portfolio_strategy(df):
        # Buy if RSI < 40 (Aggressive)
        if 'RSI' in df.columns and df['RSI'].iloc[-1] < 45:
             return {
                 'action': 'buy',
                 'size_percent': 0.1, # 10%
                 'leverage': 2,
                 'take_profit': df['close'].iloc[-1] * 1.05,
                 'stop_loss': df['close'].iloc[-1] * 0.95,
                 'reason': 'Portfolio Aggressive Buy'
             }
        return None

    bt.run(test_strategy=aggressive_portfolio_strategy)

if __name__ == "__main__":
    verify_multi_asset()
