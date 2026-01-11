
import pandas as pd
import sys
import os
import json

# Add project root to path
sys.path.append(os.getcwd())
from src.llm.client import LLMClient
from src.data.storage import DataStore

def analyze_backtest():
    trades_path = "data/backtest/ai/trades.csv"
    if not os.path.exists(trades_path):
        print(f"Error: Backtest trades file not found at {trades_path}")
        return

    df = pd.read_csv(trades_path)
    if df.empty:
        print("No trades to analyze.")
        return

    # Filter for failed trades (PnL < 0)
    failed_trades = df[df['pnl'] < 0].copy()
    print(f"Total Trades: {len(df)}")
    print(f"Failed Trades: {len(failed_trades)} ({len(failed_trades)/len(df)*100:.1f}%)")

    # Select the top 5 biggest losses to show the LLM
    biggest_losses = failed_trades.sort_values('pnl').head(5)
    
    print("\n--- Top 5 Biggest Loss Events ---")
    print(biggest_losses[['timestamp', 'symbol', 'price', 'pnl', 'reason']])

    # Initialize LLM
    llm = LLMClient()
    
    # Prepare the analysis prompt
    prompt = f"""
    You are a Senior Quantitative Analyst. You are reviewing the results of a backtest where the bot had a low win rate (29%).
    
    Here are the Top 5 Biggest Losses:
    {biggest_losses.to_json(orient='records', indent=2)}
    
    Total Trade Stats:
    - Sample Count: {len(df)} trades
    - Strategy Used: RSI + Market Regime (ADX)
    
    Assignment:
    1. Identify patterns in these losses (e.g., are they all in the same trend? did it buy a flash crash?).
    2. Propose 3 specific changes to the 'Regime-Aware' logic to reduce these losses.
    3. Suggest new indicators we should add to 'src/engine/features.py' to help you (the AI) see these traps coming.
    
    Output your analysis in a clear report.
    """

    print("\nAI is analyzing the failure patterns... (DeepSeek)")
    try:
        # We'll use a slightly different method to get raw analysis instead of a signal
        kwargs = {
            "model": llm.model,
            "messages": [
                {"role": "system", "content": "You are a professional trading mentor analyzing backtest failures."},
                {"role": "user", "content": prompt}
            ],
            "temperature": 0.3
        }
        response = llm.client.chat.completions.create(**kwargs)
        report = response.choices[0].message.content
        
        print("\n" + "="*50)
        print("   AI POST-MORTEM REPORT")
        print("="*50)
        try:
            print(report)
        except UnicodeEncodeError:
            print("(Report contains characters that cannot be printed to this console. See output file.)")
        print("="*50)
        
        # Save report
        with open("data/backtest/analysis_report.txt", "w", encoding="utf-8") as f:
            f.write(report)
        print("\nReport saved to data/backtest/analysis_report.txt")

    except Exception as e:
        print(f"Error during AI analysis: {e}")

if __name__ == "__main__":
    analyze_backtest()
