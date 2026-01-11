import pandas as pd
import os
from src.engine.backtester import Backtester
from src.engine.ai_enhanced_strategy import AIEnhancedStrategy
from src.config import Config

# Force Ollama configuration in case .env is not set correctly
os.environ["LLM_PROVIDER"] = "ollama"
os.environ["LLM_MODEL"] = "phi3.5"

def run_expert_backtest():
    """
    Runs the backtester using the Expert Trading LLM (RAG + Regime Engine).
    """
    print("🚀 Initializing Expert Trading LLM Strategy...")
    expert_strategy = AIEnhancedStrategy()
    
    # The generate_signal method of AIEnhancedStrategy returns the same 
    # dictionary format as expected by the backtester.
    
    bt = Backtester(
        symbols=["BTC/USDT"], # Focusing on one symbol for speed
        timeframe="1h", 
        initial_capital=1000.0,
        fee_pct=0.001,
        slippage_pct=0.0005,
        latency_ms=200
    )
    
    print("📈 Starting Backtest (Expert System Data Harvesting)...")
    # Using a window with padding for 200-candle warmup
    bt.run(
        test_strategy=expert_strategy.generate_signal,
        start_date="2023-12-25", # Padding for warmup
        end_date="2024-01-01"
    )

if __name__ == "__main__":
    run_expert_backtest()
