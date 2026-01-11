import os
import sys

# Ensure src is in path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), 'src')))

from src.engine.backtester import Backtester
from src.engine.ai_enhanced_strategy import AIEnhancedStrategy

def run_blind_test():
    print("🙈 NITIALIZING BLIND BACKTEST (The Final Exam) 🙈")
    print("==================================================")
    print("Rigor: Institutional (Fees: 0.1% | Slippage: 0.05%)")
    print("Window: Jan 1, 2024 -> Present (Out-of-Sample)")
    print("Strategy: AI Enhanced Strategy (Regime + Codex + LLM)")
    print("==================================================\n")

    # 1. Configure Institutional Backtester
    # Fees: 0.1% (Standard Taker)
    # Slippage: 0.05% (Realistic for mid-cap)
    bt = Backtester(
        symbols=["BTC/USDT", "ETH/USDT", "SOL/USDT"],
        timeframe="1h",
        initial_capital=10000.0,
        fee_pct=0.001, 
        slippage_pct=0.0005 
    )

    # 2. Initialize the AI Strategy
    # The strategy will use the currently configured LLM in config.py
    # (Either the base model or the fine-tuned adapter if loaded)
    ai_strategy = AIEnhancedStrategy()

    # 3. Define the Blind Window
    start_date = "2024-01-01"
    end_date = "2026-01-01" # Or present

    # 4. Run execution
    # We pass the strategy's signal generation function
    bt.run(
        start_date=start_date,
        end_date=end_date,
        test_strategy=ai_strategy.generate_signal
    )

    print("\n✅ BLIND TEST COMPLETE.")
    print("Analyze the report above. Profit Factor > 1.5 = PASSED.")

if __name__ == "__main__":
    run_blind_test()
