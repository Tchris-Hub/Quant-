
from src.llm.client import LLMClient
from src.config import Config
import os
import json

# Manually override config for testing Ollama
Config.LLM_PROVIDER = "ollama"
Config.LLM_MODEL = "gemma:2b"
Config.LLM_BASE_URL = "http://localhost:11434/v1"
Config.LLM_API_KEY = "ollama"  # Ollama doesn't need a real key but OpenAI client expects one

def test_ollama():
    print("Testing Ollama integration...")
    try:
        client = LLMClient()
        
        mock_context = {
            "symbol": "BTC/USDT",
            "price": 45000,
            "indicators": {
                "rsi": 65,
                "ema_20": 44800,
                "ema_50": 44500,
                "adx": 25
            },
            "regime": "TRENDING_BULLISH"
        }
        
        print(f"Sending request to {Config.LLM_MODEL} at {Config.LLM_BASE_URL}...")
        signal = client.get_trading_signal(mock_context)
        
        if signal:
            print("\n✓ Successfully received signal:")
            print(json.dumps(signal, indent=2))
        else:
            print("\n✗ Failed to receive signal (returned None).")
    except Exception as e:
        print(f"\n✗ Error during testing: {e}")

if __name__ == "__main__":
    test_ollama()
