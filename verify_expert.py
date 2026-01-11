import pandas as pd
import numpy as np
from src.engine.ai_enhanced_strategy import AIEnhancedStrategy

def generate_mock_data(n=250):
    """Generate 250 candles of mock data for testing."""
    df = pd.DataFrame({
        'timestamp': pd.date_range(start='2024-01-01', periods=n, freq='H'),
        'open': np.linspace(40000, 42000, n),
        'high': np.linspace(40500, 42500, n),
        'low': np.linspace(39500, 41500, n),
        'close': np.linspace(40000, 42000, n),
        'volume': np.random.randint(100, 1000, n)
    })
    # Add minimal indicators for the engine to not crash
    from src.engine.features import FeatureEngineer
    fe = FeatureEngineer()
    df = fe.add_indicators(df)
    return df

def test_expert_strategy():
    print("🚀 Initializing Expert Strategy...")
    strategy = AIEnhancedStrategy()
    
    print("📊 Generating Mock Data...")
    df = generate_mock_data()
    
    print("🧠 Generating Signal (This may take a moment for LLM/Embeddings)...")
    signal = strategy.generate_signal(df)
    
    print("\n--- EXPERT SIGNAL RESULT ---")
    import json
    print(json.dumps(signal, indent=2))
    print("----------------------------\n")
    
    # Check if logs were created
    import os
    log_files = os.listdir("logs/llm")
    if log_files:
        print(f"✅ Success: Data logged to {log_files[0]}")
    else:
        print("❌ Error: No logs found.")

if __name__ == "__main__":
    test_expert_strategy()
