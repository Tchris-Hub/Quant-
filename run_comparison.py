import os
import shutil
import pandas as pd
from src.config import Config
from datetime import datetime
from src.engine.backtester import Backtester
from src.engine.baseline_strategy import BaselineStrategy
from src.engine.ai_enhanced_strategy import AIEnhancedStrategy
from src.engine.logger import TradeLogger
from src.engine.execution import RiskManager
from src.engine.position_manager import PositionManager

def main():
    # 1. Configuration
    symbols = ["BTC/USDT"]
    timeframe = "1h"
    start_date = "2024-01-01"
    end_date = "2024-02-01" # Small window for testing
    
    print("🚀 Initializing Comparative Backtest...")
    
    # 0. Clean old data for fresh comparison
    for path in ["data/backtest/baseline", "data/backtest/ai"]:
        if os.path.exists(path):
            shutil.rmtree(path)
        os.makedirs(path)
    
    # 1. Force Local LLM for this comparison
    Config.LLM_PROVIDER = "ollama"
    Config.LLM_MODEL = "gemma:2b" # As seen in user's 'ollama list'
    Config.LLM_BASE_URL = "http://localhost:11434/v1"
    
    # 2. Setup Strategies
    baseline = BaselineStrategy()
    ai_enhanced = AIEnhancedStrategy()
    
    # 3. Run Baseline
    print("\n[1/2] Running BASELINE (Rules-Only) Strategy...")
    bt_baseline = Backtester(symbols, timeframe)
    # Redirect logs for baseline
    bt_baseline.data_dir = "data/backtest/baseline"
    if not os.path.exists(bt_baseline.data_dir): os.makedirs(bt_baseline.data_dir)
    # Re-init components with new path
    bt_baseline.logger = TradeLogger(data_dir=bt_baseline.data_dir)
    bt_baseline.risk_manager = RiskManager(data_dir=bt_baseline.data_dir) 
    bt_baseline.position_manager = PositionManager(data_dir=bt_baseline.data_dir)
    bt_baseline.run(start_date=start_date, end_date=end_date, test_strategy=baseline.generate_signal)
    
    # 4. Run AI Enhanced
    print("\n[2/2] Running AI-ENHANCED (Ollama) Strategy...")
    bt_ai = Backtester(symbols, timeframe)
    # Redirect logs for AI
    bt_ai.data_dir = "data/backtest/ai"
    if not os.path.exists(bt_ai.data_dir): os.makedirs(bt_ai.data_dir)
    # Re-init components with new path
    bt_ai.logger = TradeLogger(data_dir=bt_ai.data_dir)
    bt_ai.risk_manager = RiskManager(data_dir=bt_ai.data_dir) 
    bt_ai.position_manager = PositionManager(data_dir=bt_ai.data_dir)
    bt_ai.run(start_date=start_date, end_date=end_date, test_strategy=ai_enhanced.generate_signal)
    
    print("\n✅ Comparison Complete! Run 'python analyze_quality.py' for the breakdown.")

if __name__ == "__main__":
    main()
